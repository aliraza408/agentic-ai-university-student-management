"""Queries for attendance."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m


def registered_courses(db: Session, student_id: int) -> list[tuple[m.Course, m.Semester]]:
    query = (select(m.Course, m.Semester)
             .join(m.Enrollment, m.Enrollment.course_id == m.Course.id)
             .join(m.Semester, m.Semester.id == m.Enrollment.semester_id)
             .where(m.Enrollment.student_id == student_id, m.Enrollment.status == "registered")
             .order_by(m.Semester.start_date, m.Course.course_code))
    return list(db.execute(query))


def status_counts(db: Session, student_id: int) -> dict[tuple[int, int, str], int]:
    """Classes per (course, semester, status)."""
    keys = (m.Attendance.course_id, m.Attendance.semester_id, m.Attendance.status)
    query = select(*keys, func.count()).where(m.Attendance.student_id == student_id).group_by(*keys)
    return {(course, semester, status): count for course, semester, status, count in db.execute(query)}


def courses_awaiting_correction(db: Session, student_id: int) -> set[int]:
    query = select(m.Request.course_id).where(
        m.Request.student_id == student_id, m.Request.request_type == "attendance_correction",
        m.Request.status == "pending")
    return set(db.scalars(query))
