"""Queries for users, roles and departments."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m


def get_with_role(db: Session, user_id: int) -> tuple[m.User, str] | None:
    query = select(m.User, m.Role.name).join(m.Role, m.Role.id == m.User.role_id).where(m.User.id == user_id)
    return db.execute(query).first()


def get_by_email(db: Session, email: str) -> m.User | None:
    return db.scalar(select(m.User).where(func.lower(m.User.email) == email.lower()))


def list_with_roles(db: Session, limit: int, offset: int) -> list[tuple[m.User, str]]:
    query = (select(m.User, m.Role.name).join(m.Role, m.Role.id == m.User.role_id)
             .order_by(m.User.id).limit(limit).offset(offset))
    return list(db.execute(query))


def get_role(db: Session, name: str) -> m.Role | None:
    return db.scalar(select(m.Role).where(m.Role.name == name))


def get_department(db: Session, department_id: int) -> m.Department | None:
    return db.get(m.Department, department_id)
