"""Attendance for a student's registered courses, behind a permission check."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.core import attendance, permissions
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, RuleError
from app.core.permissions import CurrentUser
from app.repositories import attendance_repository, student_repository
from app.services import audit_service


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


def mark(db: Session, user: CurrentUser, course_id: int, student_id: int, day: date, status: str):
    """Records or changes one class for a student on a course."""
    entry = attendance_repository.get_entry(db, student_id, course_id, day, lock=True)
    semesters = permissions.require_attendance_marking(db, user, course_id, student_id, entry, status)
    if day > date.today():
        raise RuleError("A class in the future cannot be marked")
    semester_id = next((number for number in semesters
                        if (term := attendance_repository.get_semester(db, number))
                        and term.start_date <= day <= term.end_date), None)
    if semester_id is None:
        raise RuleError("That date is outside the semester you teach this student in")
    old = entry and entry.status
    if entry is None:
        entry = attendance_repository.add(db, student_id=student_id, course_id=course_id,
                                          semester_id=semester_id, attendance_date=day, status=status,
                                          marked_by=user.id)
    elif old != status:
        entry.status, entry.marked_by = status, user.id
    if old != status:
        audit_service.record(db, user.id, "attendance_marked", "attendance", entry.id,
                             old_values=old and {"status": old}, new_values={"status": status})
    db.commit()
    return entry
