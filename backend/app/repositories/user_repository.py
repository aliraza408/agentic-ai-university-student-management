"""Queries for users, roles and departments."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m


def get_with_role(db: Session, user_id: int) -> tuple[m.User, str] | None:
    query = select(m.User, m.Role.name).join(m.Role, m.Role.id == m.User.role_id).where(m.User.id == user_id)
    return db.execute(query).first()


def get_by_email(db: Session, email: str) -> m.User | None:
    return db.scalar(select(m.User).where(func.lower(m.User.email) == email.lower()))


def list_with_details(db: Session, limit: int, offset: int, role: str | None = None,
                      user_id: int | None = None):
    """Rows of (user, role name, student, teacher, department); the last three may be None."""
    department = func.coalesce(m.Student.department_id, m.Teacher.department_id)
    query = (select(m.User, m.Role.name, m.Student, m.Teacher, m.Department)
             .join(m.Role, m.Role.id == m.User.role_id)
             .outerjoin(m.Student, m.Student.user_id == m.User.id)
             .outerjoin(m.Teacher, m.Teacher.user_id == m.User.id)
             .outerjoin(m.Department,
                        (m.Department.id == department) | (m.Department.hod_user_id == m.User.id))
             .order_by(m.User.id).limit(limit).offset(offset))
    if role:
        query = query.where(m.Role.name == role)
    if user_id:
        query = query.where(m.User.id == user_id)
    return list(db.execute(query))


def get_role(db: Session, name: str) -> m.Role | None:
    return db.scalar(select(m.Role).where(m.Role.name == name))


def get_department(db: Session, department_id: int) -> m.Department | None:
    return db.get(m.Department, department_id)
