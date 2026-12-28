"""Attendance for a student's registered courses, behind a permission check."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core import attendance, permissions
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.permissions import CurrentUser
from app.repositories import attendance_repository, student_repository


@dataclass(frozen=True)
class CourseAttendance:
    course_code: str
    course_name: str
    semester: str
    figures: attendance.Figures
    correction_pending: bool


def summary(db: Session, user: CurrentUser, student_id: int) -> list[CourseAttendance]:
    scope = permissions.attendance_scope(db, user, student_id)
    if not student_repository.get(db, student_id):
        raise NotFoundError("Student not found")
    counts = attendance_repository.status_counts(db, student_id)
    pending = attendance_repository.courses_awaiting_correction(db, student_id)
    minimum = get_settings().attendance_minimum_percent
    return [
        CourseAttendance(
            course.course_code, course.course_name, semester.name,
            attendance.summarize(*(counts.get((course.id, semester.id, status), 0)
                                   for status in ("present", "absent", "excused")), minimum=minimum),
            course.id in pending)
        for course, semester in attendance_repository.registered_courses(db, student_id)
        if scope is None or (course.id, semester.id) in scope
    ]
