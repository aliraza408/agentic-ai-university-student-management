"""Who may access what. Every rule is checked against the database.

A refusal is the same whether or not the record exists, so IDs cannot be probed.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.exceptions import PermissionDenied
from app.repositories import academic_repository, attendance_repository, student_repository, user_repository


@dataclass(frozen=True)
class CurrentUser:
    id: int
    full_name: str
    email: str
    role: str


def _heads_department(db: Session, user: CurrentUser, department_id: int) -> bool:
    if user.role != "hod":
        return False
    department = user_repository.get_department(db, department_id)
    return department is not None and department.hod_user_id == user.id


def _is_student(db: Session, user: CurrentUser, student_id: int) -> bool:
    if user.role != "student":
        return False
    own = student_repository.get_by_user_id(db, user.id)
    return own is not None and own.id == student_id


def require_academic_access(db: Session, user: CurrentUser, student_id: int) -> None:
    """Profile and results: the student, the HOD of their department, or an admin."""
    if user.role == "admin" or _is_student(db, user, student_id):
        return
    student = student_repository.get(db, student_id)
    if student and _heads_department(db, user, student.department_id):
        return
    raise PermissionDenied()


def attendance_scope(db: Session, user: CurrentUser, student_id: int) -> set[tuple[int, int]] | None:
    """Which (course, semester) attendance the user may see; None means all of the student's.

    The student, the HOD of their department and an admin see all. A teacher sees only
    the courses they are assigned to, in the semester they teach them.
    """
    if user.role == "admin" or _is_student(db, user, student_id):
        return None
    student = student_repository.get(db, student_id)
    if student and _heads_department(db, user, student.department_id):
        return None
    if student and user.role == "teacher":
        taught = academic_repository.assignments_for_student(db, user.id, student_id)
        if taught:
            return taught
    raise PermissionDenied()


def require_fee_access(db: Session, user: CurrentUser, student_id: int) -> None:
    """Fee records: the student, the finance officer, or an admin."""
    if user.role in ("admin", "finance_officer") or _is_student(db, user, student_id):
        return
    raise PermissionDenied()


def require_fee_overview(user: CurrentUser) -> None:
    """All students' vouchers: the finance officer or an admin."""
    if user.role not in ("admin", "finance_officer"):
        raise PermissionDenied()


def require_fee_management(user: CurrentUser) -> None:
    """Issuing vouchers and recording payments: the finance officer or an admin."""
    if user.role not in ("admin", "finance_officer"):
        raise PermissionDenied()


def require_course_access(db: Session, user: CurrentUser, course_id: int) -> None:
    """Class list: an assigned teacher, the HOD of the course's department, or an admin."""
    if user.role == "admin":
        return
    if user.role == "teacher" and academic_repository.is_assigned(db, user.id, course_id):
        return
    course = academic_repository.get_course(db, course_id)
    if course and _heads_department(db, user, course.department_id):
        return
    raise PermissionDenied()


def require_chat_access(user: CurrentUser, chat) -> None:
    """A chat is visible to its owner only, staff and admins included."""
    if chat is None or chat.user_id != user.id:
        raise PermissionDenied()


def require_department_access(db: Session, user: CurrentUser, department_id: int) -> None:
    if user.role == "admin" or _heads_department(db, user, department_id):
        return
    raise PermissionDenied()


def _may_decide(db: Session, user: CurrentUser, request) -> bool:
    """Finance decides installments; the course's HOD exceptions; the teacher or HOD corrections.

    An admin may decide any of them.
    """
    if user.role == "admin":
        return True
    if request.request_type == "fee_installment":
        return user.role == "finance_officer"
    if request.request_type == "prerequisite_exception":
        course = academic_repository.get_course(db, request.course_id)
        return _heads_department(db, user, course.department_id)
    student = student_repository.get(db, request.student_id)
    if _heads_department(db, user, student.department_id):
        return True
    if user.role != "teacher":
        return False
    entry = attendance_repository.get(db, request.attendance_id)
    return (entry.course_id, entry.semester_id) in academic_repository.assignments_for_student(
        db, user.id, request.student_id)


def require_request_view(db: Session, user: CurrentUser, request) -> None:
    if not (_is_student(db, user, request.student_id) or _may_decide(db, user, request)):
        raise PermissionDenied()


def require_request_decision(db: Session, user: CurrentUser, request) -> None:
    if not _may_decide(db, user, request):
        raise PermissionDenied()


def require_attendance_marking(db: Session, user: CurrentUser, course_id: int, student_id: int,
                               entry, status: str) -> set[int]:
    """The assigned teacher or an admin marks attendance. Returns the semesters the class may belong to.

    A class corrected on an approved request is changed only by the HOD of the student's
    department or an admin, so that one teacher cannot undo a reviewed decision.
    """
    if user.role == "admin":
        enrolled = academic_repository.enrolled_semester_ids(db, student_id, course_id)
        if not enrolled:
            raise PermissionDenied("The student is not enrolled in this course")
        return enrolled
    corrected = entry is not None and attendance_repository.has_approved_correction(db, entry.id)
    if corrected:
        student = student_repository.get(db, student_id)
        if student and _heads_department(db, user, student.department_id):
            return {entry.semester_id}
    semesters = set()
    if user.role == "teacher":
        semesters = {semester for course, semester
                     in academic_repository.assignments_for_student(db, user.id, student_id)
                     if course == course_id}
    if not semesters:
        raise PermissionDenied()
    if corrected and status != entry.status:
        raise PermissionDenied("This class was corrected on an approved request. "
                               "Only the head of department or an admin can change it.")
    return semesters
