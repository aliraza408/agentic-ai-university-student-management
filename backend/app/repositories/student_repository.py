"""Queries for students."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m


def _with_names():
    return select(m.Student, m.User.full_name).join(m.User, m.User.id == m.Student.user_id)


def get(db: Session, student_id: int) -> m.Student | None:
    return db.get(m.Student, student_id)


def get_by_user_id(db: Session, user_id: int) -> m.Student | None:
    return db.scalar(select(m.Student).where(m.Student.user_id == user_id))


def get_by_registration(db: Session, registration_number: str) -> m.Student | None:
    return db.scalar(select(m.Student).where(m.Student.registration_number == registration_number))


def get_named(db: Session, student_id: int) -> tuple[m.Student, str] | None:
    return db.execute(_with_names().where(m.Student.id == student_id)).first()


def list_by_department(db: Session, department_id: int) -> list[tuple[m.Student, str]]:
    query = _with_names().where(m.Student.department_id == department_id).order_by(m.Student.registration_number)
    return list(db.execute(query))


def list_by_course(db: Session, course_id: int, semester_ids: list[int] | None) -> list[tuple[m.Student, str]]:
    """Students enrolled in a course, optionally only in the given semesters."""
    enrolled = select(m.Enrollment.student_id).where(
        m.Enrollment.course_id == course_id, m.Enrollment.status != "withdrawn")
    if semester_ids is not None:
        enrolled = enrolled.where(m.Enrollment.semester_id.in_(semester_ids))
    query = _with_names().where(m.Student.id.in_(enrolled)).order_by(m.Student.registration_number)
    return list(db.execute(query))


def list_all(db: Session) -> list[tuple[m.Student, str]]:
    return list(db.execute(_with_names().order_by(m.Student.registration_number)))
