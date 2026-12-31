"""Submitting, listing and deciding student requests. Every rule is enforced here.

A request is first prepared (checked, nothing written) and then submitted, which checks again.
Nothing in a student's record changes without a staff decision.
"""

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_DOWN, Decimal

from sqlalchemy.orm import Session

from app.core import permissions
from app.core.attendance import working_days_after
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, RuleError
from app.core.permissions import CurrentUser
from app.repositories import (academic_repository, attendance_repository, fee_repository,
                              request_repository)
from app.services import academic_service, audit_service


@dataclass(frozen=True)
class Draft:
    """A request that passes every rule, not yet saved."""

    request_type: str
    summary: str  # what the student is asked to confirm
    links: dict[str, int]
    request_data: dict


@dataclass(frozen=True)
class RequestView:
    id: int
    request_type: str
    status: str
    registration_number: str
    description: str
    course_code: str | None
    voucher_number: str | None
    attendance_date: date | None
    details: dict
    decision_comments: str | None
    created_at: object


def _no_duplicate(db: Session, student_id: int, request_type: str, column: str, value: int) -> None:
    if request_repository.has_pending(db, student_id, request_type, column, value):
        raise ConflictError("A request for this is already pending review")


def _course(db: Session, course_code: str):
    course = academic_repository.get_course_by_code(db, course_code.replace("-", "").replace(" ", ""))
    if not course:
        raise NotFoundError("Course not found")
    return course


def prepare_attendance_correction(db: Session, user: CurrentUser, course_code: str, day: date,
                                  requested_status: str) -> Draft:
    student_id = academic_service.own_student_id(db, user)
    if requested_status not in ("present", "excused"):
        raise RuleError("A correction can ask for present or excused")
    course = _course(db, course_code)
    entry = attendance_repository.get_entry(db, student_id, course.id, day)
    if not entry:
        raise NotFoundError(f"There is no attendance entry for {course.course_code} on {day:%d %B %Y}")
    if entry.status == requested_status:
        raise RuleError(f"That class is already marked {entry.status}")
    days = get_settings().attendance_correction_working_days
    last_day = working_days_after(entry.updated_at.astimezone().date(), days)
    if date.today() > last_day:
        raise RuleError(f"The {days} working days to request this ended on {last_day:%d %B %Y}. "
                        "Please contact your instructor or department.")
    _no_duplicate(db, student_id, "attendance_correction", "attendance_id", entry.id)
    return Draft(
        "attendance_correction",
        f"correct {course.course_code} on {day:%d %B %Y} from {entry.status} to {requested_status}",
        {"attendance_id": entry.id, "course_id": course.id}, {"requested_status": requested_status})


def _add_months(day: date, months: int) -> date:
    year, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + year, month + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def _equal_schedule(amount: Decimal, first_due: date, count: int) -> list[tuple[Decimal, date]]:
    """Equal parts, a month apart from the current due date; the last takes the remainder."""
    part = (amount / count).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    amounts = [part] * (count - 1) + [amount - part * (count - 1)]
    return [(value, _add_months(first_due, number)) for number, value in enumerate(amounts)]


def prepare_fee_installment(db: Session, user: CurrentUser, voucher_number: str | None = None,
                            count: int | None = None,
                            installments: list[tuple[Decimal, date]] | None = None) -> Draft:
    student_id = academic_service.own_student_id(db, user)
    owing = [(voucher, voucher.total_amount - paid)
             for voucher, paid in fee_repository.vouchers_with_paid(db, student_id)
             if voucher.total_amount > paid]
    if voucher_number:
        owing = [row for row in owing if row[0].voucher_number.upper() == voucher_number.upper()]
    if not owing:
        raise RuleError("There is no outstanding fee voucher to split into installments")
    if len(owing) > 1:
        raise RuleError("Say which voucher: " + ", ".join(voucher.voucher_number for voucher, _ in owing))
    voucher, amount = owing[0]
    if date.today() >= voucher.due_date:
        raise RuleError(f"Installments must be requested before the due date, {voucher.due_date:%d %B %Y}. "
                        "Please contact the Finance Office.")
    most = get_settings().max_installments
    number = len(installments) if installments else count
    if not number or not 2 <= number <= most:
        raise RuleError(f"Choose between 2 and {most} installments")
    schedule = installments or _equal_schedule(amount, voucher.due_date, number)
    if any(value <= 0 for value, _ in schedule) or sum(value for value, _ in schedule) != amount:
        raise RuleError(f"The installments must add up to the amount owed, PKR {amount:,.2f}")
    dates = [due for _, due in schedule]
    if dates[0] < date.today() or any(later <= earlier for earlier, later in zip(dates, dates[1:])):
        raise RuleError("Due dates must be in order and not in the past")
    _no_duplicate(db, student_id, "fee_installment", "voucher_id", voucher.id)
    parts = "; ".join(f"PKR {value:,.2f} by {due:%d %B %Y}" for value, due in schedule)
    return Draft(
        "fee_installment",
        f"pay voucher {voucher.voucher_number} (PKR {amount:,.2f}) in {number} installments: {parts}",
        {"voucher_id": voucher.id},
        {"installments": [{"amount": f"{value:.2f}", "due_date": due.isoformat()} for value, due in schedule]})


def prepare_prerequisite_exception(db: Session, user: CurrentUser, course_code: str) -> Draft:
    student_id = academic_service.own_student_id(db, user)
    course = _course(db, course_code)
    check = academic_service.prerequisite_check(db, user, student_id, course.course_code)
    if check.enrollment in ("registered", "completed"):
        raise RuleError(f"You are already {check.enrollment} in {course.course_code}")
    if check.met:
        raise RuleError(f"You already meet the prerequisite for {course.course_code}, "
                        "so no exception is needed")
    _no_duplicate(db, student_id, "prerequisite_exception", "course_id", course.id)
    missing = [p.course_code for p in check.required if not p.passed]
    return Draft(
        "prerequisite_exception",
        f"take {course.course_code} {course.course_name} without having passed {', '.join(missing)}",
        {"course_id": course.id}, {"missing_prerequisites": missing})


PREPARE = {
    "attendance_correction": prepare_attendance_correction,
    "fee_installment": prepare_fee_installment,
    "prerequisite_exception": prepare_prerequisite_exception,
}


def submit(db: Session, user: CurrentUser, request_type: str, reason: str,
           confirmed_summary: str | None = None, **details) -> RequestView:
    student_id = academic_service.own_student_id(db, user)
    request_repository.lock_student(db, student_id)
    draft = PREPARE[request_type](db, user, **details)
    if confirmed_summary and draft.summary != confirmed_summary:
        raise ConflictError("The records changed since you were asked to confirm. Please send the request again.")
    request = request_repository.add(
        db, student_id=student_id, request_type=draft.request_type, description=reason,
        request_data=draft.request_data, **draft.links)
    audit_service.record(db, user.id, "request_submitted", "requests", request.id,
                         new_values={"request_type": request_type, "status": "pending"})
    view = _view(db, request)
    db.commit()
    return view


def _view(db: Session, request) -> RequestView:
    number, course, voucher, day = request_repository.references(db, request)
    approval = request_repository.approval_for(db, request.id)
    return RequestView(request.id, request.request_type, request.status, number, request.description, course,
                       voucher, day, request.request_data, approval and approval.comments, request.created_at)


def _allowed(check, db, user, request) -> bool:
    try:
        check(db, user, request)
    except permissions.PermissionDenied:
        return False
    return True


def list_requests(db: Session, user: CurrentUser, status: str | None = None) -> list[RequestView]:
    """A student's own requests; for staff, those they may see."""
    own = academic_service.own_student_id(db, user) if user.role == "student" else None
    return [_view(db, request) for request in request_repository.list_all(db, status, own)
            if _allowed(permissions.require_request_view, db, user, request)]


def get_request(db: Session, user: CurrentUser, request_id: int) -> RequestView:
    request = request_repository.get(db, request_id)
    if not request:
        # Only an admin learns that no such request exists.
        raise NotFoundError("Request not found") if user.role == "admin" else permissions.PermissionDenied()
    permissions.require_request_view(db, user, request)
    return _view(db, request)


def start_review(db: Session, request_id: int) -> str | None:
    """Records the approval graph's thread on an attendance correction. Other types have none."""
    request = request_repository.get(db, request_id)
    if not request or request.request_type != "attendance_correction":
        return None
    if not request.thread_id:
        request.thread_id = f"attendance-request-{request.id}"
        db.commit()
    return request.thread_id


def _decidable(db: Session, user: CurrentUser, request_id: int, decision: str, comments: str | None,
               lock: bool = False):
    request = request_repository.get(db, request_id, lock=lock)
    if not request:
        raise permissions.PermissionDenied()
    permissions.require_request_decision(db, user, request)
    if request.status != "pending":
        raise ConflictError(f"This request is already {request.status}")
    if decision == "rejected" and not (comments or "").strip():
        raise RuleError("Give a reason when rejecting")
    return request


def check_decision(db: Session, user: CurrentUser, request_id: int, decision: str,
                   comments: str | None) -> str:
    """Raises if this user may not decide this request now. Returns the request type."""
    return _decidable(db, user, request_id, decision, comments).request_type


def _correct_attendance(db: Session, user: CurrentUser, request) -> None:
    entry = attendance_repository.get(db, request.attendance_id, lock=True)
    status = request.request_data["requested_status"]
    if entry.status == status:
        return  # already corrected, for example by the teacher
    audit_service.record(db, user.id, "attendance_corrected", "attendance", entry.id,
                         old_values={"status": entry.status}, new_values={"status": status})
    entry.status, entry.marked_by = status, user.id


def _check_balance(db: Session, request) -> None:
    number = request_repository.references(db, request)[2]
    voucher = fee_repository.get_voucher(db, number, lock=True)
    owed = voucher.total_amount - fee_repository.paid_total(db, voucher.id)
    if sum(Decimal(part["amount"]) for part in request.request_data["installments"]) != owed:
        raise RuleError(f"The amount owed is now PKR {owed:,.2f}, so this schedule no longer matches. "
                        "Reject it and ask the student to submit a new one.")


def decide(db: Session, user: CurrentUser, request_id: int, decision: str,
           comments: str | None) -> RequestView:
    """Saves the decision and any change it causes together, or nothing."""
    request = _decidable(db, user, request_id, decision, comments, lock=True)
    if request.request_type == "attendance_correction" and decision == "approved":
        _correct_attendance(db, user, request)
    elif request.request_type == "fee_installment" and decision == "approved":
        _check_balance(db, request)
    request.status = decision
    request_repository.add_approval(db, request_id=request.id, reviewer_id=user.id,
                                    decision=decision, comments=comments)
    audit_service.record(db, user.id, f"request_{decision}", "requests", request.id,
                         old_values={"status": "pending"}, new_values={"status": decision})
    db.flush()
    view = _view(db, request)
    db.commit()
    return view
