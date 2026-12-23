"""Profiles, class lists and results, each behind a permission check."""

from sqlalchemy.orm import Session

from app.core import permissions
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
