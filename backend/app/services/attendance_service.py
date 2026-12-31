"""Attendance for a student's registered courses, behind a permission check."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from app.core import attendance, permissions
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, RuleError
from app.core.permissions import CurrentUser
from app.repositories import academic_repository, attendance_repository, student_repository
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


@dataclass(frozen=True)
class ClassEntry:
    attendance_id: int
    course_id: int
    course_code: str
    semester: str
    attendance_date: date
    status: str
    corrected: bool  # changed by an approved request
    correction_pending: bool


@dataclass(frozen=True)
class SheetRow:
    student_id: int
    registration_number: str
    full_name: str
    status: str | None  # None: not marked on that day
    corrected: bool


def classes(db: Session, user: CurrentUser, student_id: int, course_code: str | None = None) -> list[ClassEntry]:
    """A student's classes one by one, within the same scope as the summary."""
    scope = permissions.attendance_scope(db, user, student_id)
    if not student_repository.get(db, student_id):
        raise NotFoundError("Student not found")
    wanted = course_code and course_code.replace("-", "").replace(" ", "").upper()
    rows = [(entry, course, semester) for entry, course, semester in attendance_repository.classes(db, student_id)
            if (scope is None or (course.id, entry.semester_id) in scope)
            and (not wanted or course.course_code.upper() == wanted)]
    requests = attendance_repository.correction_requests(db, [entry.id for entry, _, _ in rows])
    return [ClassEntry(entry.id, course.id, course.course_code, semester, entry.attendance_date, entry.status,
                       (entry.id, "approved") in requests, (entry.id, "pending") in requests)
            for entry, course, semester in rows]


def sheet(db: Session, user: CurrentUser, course_id: int, day: date) -> list[SheetRow]:
    """The class list of a course with each student's mark on one day."""
    permissions.require_course_access(db, user, course_id)
    if not academic_repository.get_course(db, course_id):
        raise NotFoundError("Course not found")
    semesters = attendance_repository.semester_ids_on(db, day)
    if user.role == "teacher":
        assigned = academic_repository.assigned_semester_ids(db, user.id, course_id)
        semesters = [number for number in semesters if number in assigned]
    marked = attendance_repository.on_day(db, course_id, day)
    requests = attendance_repository.correction_requests(db, [entry.id for entry in marked.values()])
    rows = []
    for student, full_name in student_repository.list_by_course(db, course_id, semesters):
        entry = marked.get(student.id)
        rows.append(SheetRow(student.id, student.registration_number, full_name, entry and entry.status,
                             bool(entry) and (entry.id, "approved") in requests))
    return rows
