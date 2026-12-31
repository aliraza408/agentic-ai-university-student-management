"""Departments, semesters and courses."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m


def departments(db: Session) -> list[tuple[m.Department, str | None]]:
    """Each department with the name of its head."""
    query = (select(m.Department, m.User.full_name)
             .outerjoin(m.User, m.User.id == m.Department.hod_user_id)
             .order_by(m.Department.id))
    return list(db.execute(query))


def semesters(db: Session) -> list[m.Semester]:
    return list(db.scalars(select(m.Semester).order_by(m.Semester.start_date)))


def courses(db: Session) -> list[m.Course]:
    return list(db.scalars(select(m.Course).order_by(m.Course.course_code)))
