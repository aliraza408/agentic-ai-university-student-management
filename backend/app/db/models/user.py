"""Roles, users, departments, students and teachers."""

from datetime import datetime

from sqlalchemy import CheckConstraint, Index, String, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import Base, foreign_key, one_of, timestamp

ROLE_NAMES = ("student", "teacher", "hod", "finance_officer", "admin")


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = (one_of("name", *ROLE_NAMES),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), unique=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[int] = foreign_key("roles.id", index=True)
    is_active: Mapped[bool] = mapped_column(server_default=true())
    created_at: Mapped[datetime] = timestamp()


# Email is unique regardless of letter case.
Index("uq_users_email_lower", func.lower(User.email), unique=True)


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    code: Mapped[str] = mapped_column(String(10), unique=True)
    hod_user_id: Mapped[int | None] = foreign_key("users.id", unique=True)


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (CheckConstraint("current_semester > 0", name="current_semester_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = foreign_key("users.id", unique=True)
    registration_number: Mapped[str] = mapped_column(String(30), unique=True)
    department_id: Mapped[int] = foreign_key("departments.id", index=True)
    admission_year: Mapped[int]
    current_semester: Mapped[int]


class Teacher(Base):
    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = foreign_key("users.id", unique=True)
    department_id: Mapped[int] = foreign_key("departments.id", index=True)
    designation: Mapped[str] = mapped_column(String(80))
