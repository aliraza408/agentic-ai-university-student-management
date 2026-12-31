"""The head of department's academic summary. Fee records are not part of it."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.core import permissions
from app.core.permissions import CurrentUser
from app.repositories import request_repository, student_repository
from app.services import academic_service, attendance_service


@dataclass(frozen=True)
class StudentSummary:
    student_id: int
    registration_number: str
    full_name: str
    current_semester: int
    cgpa: Decimal | None
    credit_hours: int
    failed_courses: list[str]  # courses whose latest graded attempt is a fail
    low_attendance_courses: list[str]  # registered courses below the minimum
    pending_requests: int


@dataclass(frozen=True)
class DepartmentSummary:
    department_id: int
    student_count: int
    average_cgpa: Decimal | None
    students_with_failed_courses: int
    students_with_low_attendance: int
    pending_requests: int
    students: list[StudentSummary]


def _failed_courses(rows) -> list[str]:
    latest = {}
    for _, course, _, result in rows:  # oldest semester first
        if result and result.result_status in ("pass", "fail"):
            latest[course.course_code] = result.result_status
    return sorted(code for code, outcome in latest.items() if outcome == "fail")


def academic_summary(db: Session, user: CurrentUser, department_id: int) -> DepartmentSummary:
    permissions.require_department_access(db, user, department_id)
    # Only requests about studies: installment requests are finance records.
    pending = [r.student_id for r in request_repository.list_all(db, "pending")
               if r.request_type != "fee_installment"]
    students = []
    for student, full_name in student_repository.list_by_department(db, department_id):
        gpa = academic_service.gpa_summary(db, user, student.id)
        courses = attendance_service.summary(db, user, student.id)
        students.append(StudentSummary(
            student.id, student.registration_number, full_name, student.current_semester,
            gpa.cgpa, gpa.credit_hours, _failed_courses(academic_service.results(db, user, student.id)),
            [c.course_code for c in courses if c.figures.meets_minimum is False],
            pending.count(student.id)))
    graded = [s.cgpa for s in students if s.cgpa is not None]
    average = (sum(graded) / len(graded)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if graded else None
    return DepartmentSummary(
        department_id, len(students), average,
        sum(bool(s.failed_courses) for s in students),
        sum(bool(s.low_attendance_courses) for s in students),
        sum(s.pending_requests for s in students), students)
