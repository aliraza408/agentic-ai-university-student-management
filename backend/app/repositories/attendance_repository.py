"""Queries for attendance."""

from datetime import date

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


def has_approved_correction(db: Session, attendance_id: int) -> bool:
    query = select(m.Request.id).where(
        m.Request.attendance_id == attendance_id, m.Request.request_type == "attendance_correction",
        m.Request.status == "approved")
    return db.scalar(query.limit(1)) is not None


def get(db: Session, attendance_id: int, lock: bool = False) -> m.Attendance | None:
    """`lock` holds the class until the transaction ends, so two changes cannot cross."""
    return db.get(m.Attendance, attendance_id, with_for_update=lock or None)


def get_entry(db: Session, student_id: int, course_id: int, day: date,
              lock: bool = False) -> m.Attendance | None:
    query = select(m.Attendance).where(
        m.Attendance.student_id == student_id, m.Attendance.course_id == course_id,
        m.Attendance.attendance_date == day)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalar(query)


def get_semester(db: Session, semester_id: int) -> m.Semester | None:
    return db.get(m.Semester, semester_id)


def add(db: Session, **values) -> m.Attendance:
    entry = m.Attendance(**values)
    db.add(entry)
    db.flush()
    return entry


def classes(db: Session, student_id: int) -> list[tuple[m.Attendance, m.Course, str]]:
    """Every marked class of a student, newest first."""
    query = (select(m.Attendance, m.Course, m.Semester.name)
             .join(m.Course, m.Course.id == m.Attendance.course_id)
             .join(m.Semester, m.Semester.id == m.Attendance.semester_id)
             .where(m.Attendance.student_id == student_id)
             .order_by(m.Attendance.attendance_date.desc(), m.Course.course_code))
    return list(db.execute(query))


def on_day(db: Session, course_id: int, day: date) -> dict[int, m.Attendance]:
    query = select(m.Attendance).where(m.Attendance.course_id == course_id,
                                       m.Attendance.attendance_date == day)
    return {entry.student_id: entry for entry in db.scalars(query)}


def correction_requests(db: Session, attendance_ids: list[int]) -> set[tuple[int, str]]:
    """(attendance ID, request status) of the correction requests on these classes."""
    query = select(m.Request.attendance_id, m.Request.status).where(
        m.Request.request_type == "attendance_correction", m.Request.attendance_id.in_(attendance_ids))
    return {(row.attendance_id, row.status) for row in db.execute(query)}


def semester_ids_on(db: Session, day: date) -> list[int]:
    query = select(m.Semester.id).where(m.Semester.start_date <= day, m.Semester.end_date >= day)
    return list(db.scalars(query))
