"""Queries for student requests and their decisions."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m


def lock_student(db: Session, student_id: int) -> None:
    """Makes one student's submissions wait for each other, so duplicates cannot slip through."""
    db.execute(select(m.Student.id).where(m.Student.id == student_id).with_for_update())


def get(db: Session, request_id: int, lock: bool = False) -> m.Request | None:
    query = select(m.Request).where(m.Request.id == request_id)
    return db.scalar(query.with_for_update() if lock else query)


def has_pending(db: Session, student_id: int, request_type: str, column: str, value: int) -> bool:
    query = select(m.Request.id).where(
        m.Request.student_id == student_id, m.Request.request_type == request_type,
        m.Request.status == "pending", getattr(m.Request, column) == value)
    return db.scalar(query.limit(1)) is not None


def list_all(db: Session, status: str | None = None, student_id: int | None = None) -> list[m.Request]:
    query = select(m.Request).order_by(m.Request.created_at.desc(), m.Request.id.desc())
    if status:
        query = query.where(m.Request.status == status)
    if student_id:
        query = query.where(m.Request.student_id == student_id)
    return list(db.scalars(query))


def add(db: Session, **values) -> m.Request:
    request = m.Request(**values)
    db.add(request)
    db.flush()
    return request


def add_approval(db: Session, **values) -> None:
    db.add(m.Approval(**values))


def approval_for(db: Session, request_id: int) -> m.Approval | None:
    return db.scalar(select(m.Approval).where(m.Approval.request_id == request_id))


def references(db: Session, request: m.Request) -> tuple[str, str | None, str | None, object]:
    """(registration number, course code, voucher number, attendance date) of a request."""
    student = db.get(m.Student, request.student_id)
    course = db.get(m.Course, request.course_id) if request.course_id else None
    voucher = db.get(m.FeeVoucher, request.voucher_id) if request.voucher_id else None
    entry = db.get(m.Attendance, request.attendance_id) if request.attendance_id else None
    return (student.registration_number, course and course.course_code,
            voucher and voucher.voucher_number, entry and entry.attendance_date)
