"""Profiles, class lists and results, each behind a permission check."""

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import gpa, permissions
from app.core.exceptions import NotFoundError, PermissionDenied
from app.core.permissions import CurrentUser
from app.repositories import academic_repository, student_repository


def own_student_id(db: Session, user: CurrentUser) -> int:
    student = student_repository.get_by_user_id(db, user.id) if user.role == "student" else None
    if not student:
        raise PermissionDenied("Only students have their own student records")
    return student.id


def profile(db: Session, user: CurrentUser, student_id: int):
    permissions.require_academic_access(db, user, student_id)
    found = student_repository.get_named(db, student_id)
    if not found:
        raise NotFoundError("Student not found")
    return found


def results(db: Session, user: CurrentUser, student_id: int):
    profile(db, user, student_id)
    return academic_repository.results_for_student(db, student_id)


def assigned_courses(db: Session, user: CurrentUser):
    if user.role != "teacher":
        raise PermissionDenied("Only teachers have assigned courses")
    return academic_repository.assigned_courses(db, user.id)


def course_students(db: Session, user: CurrentUser, course_id: int):
    permissions.require_course_access(db, user, course_id)
    if not academic_repository.get_course(db, course_id):
        raise NotFoundError("Course not found")
    # A teacher sees only the semesters they are assigned to.
    semesters = (academic_repository.assigned_semester_ids(db, user.id, course_id)
                 if user.role == "teacher" else None)
    return student_repository.list_by_course(db, course_id, semesters)


def department_students(db: Session, user: CurrentUser, department_id: int):
    permissions.require_department_access(db, user, department_id)
    return student_repository.list_by_department(db, department_id)


@dataclass(frozen=True)
class GpaSummary:
    semesters: list[tuple[str, Decimal]]  # (semester name, GPA), oldest first
    cgpa: Decimal | None
    credit_hours: int  # counted in the CGPA


@dataclass(frozen=True)
class Prerequisite:
    course_code: str
    course_name: str
    passed: bool


@dataclass(frozen=True)
class PrerequisiteCheck:
    course_code: str
    course_name: str
    required: list[Prerequisite]
    approved_exception: bool
    met: bool
    enrollment: str | None  # the student's latest enrollment in the course itself


def _attempt(course, status, result) -> gpa.Attempt:
    return gpa.Attempt(course.id, course.credit_hours, status,
                       result and result.result_status, result and result.grade_points)


def gpa_summary(db: Session, user: CurrentUser, student_id: int) -> GpaSummary:
    rows = results(db, user, student_id)
    by_semester: dict[str, list[gpa.Attempt]] = {}
    for semester, course, status, result in rows:
        by_semester.setdefault(semester, []).append(_attempt(course, status, result))
    attempts = [a for group in by_semester.values() for a in group]
    return GpaSummary(
        [(name, value) for name, group in by_semester.items() if (value := gpa.gpa(group)) is not None],
        gpa.cgpa(attempts), sum(a.credit_hours for a in gpa.latest_graded(attempts).values()))


def prerequisite_check(db: Session, user: CurrentUser, student_id: int, course_code: str) -> PrerequisiteCheck:
    rows = results(db, user, student_id)
    course = academic_repository.get_course_by_code(db, course_code.replace("-", "").replace(" ", ""))
    if not course:
        raise NotFoundError("Course not found")
    attempts = [_attempt(c, status, result) for _, c, status, result in rows]
    required = [Prerequisite(c.course_code, c.course_name, gpa.passed(attempts, c.id))
                for c in academic_repository.courses_by_id(db, course.prerequisite_course_ids)]
    exception = academic_repository.has_approved_exception(db, student_id, course.id)
    own = [status for _, c, status, _ in rows if c.id == course.id]
    return PrerequisiteCheck(course.course_code, course.course_name, required, exception,
                             all(p.passed for p in required) or exception, own[-1] if own else None)
