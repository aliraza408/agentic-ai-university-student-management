"""Database fixtures: a separate test database, built by the real migrations."""

import os
from datetime import date
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import models as m


@pytest.fixture(scope="session")
def engine():
    original = make_url(get_settings().database_url)
    test_url = original.set(database=f"{original.database}_test")

    admin = create_engine(original, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        exists = connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": test_url.database}
        )
        if not exists:
            connection.execute(text(f'CREATE DATABASE "{test_url.database}"'))
    admin.dispose()

    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_url.render_as_string(hide_password=False)
    get_settings.cache_clear()
    alembic = Config("alembic.ini")
    command.upgrade(alembic, "head")

    engine = create_engine(test_url)
    yield engine
    engine.dispose()
    command.downgrade(alembic, "base")
    if previous is None:
        del os.environ["DATABASE_URL"]
    else:
        os.environ["DATABASE_URL"] = previous
    get_settings.cache_clear()


@pytest.fixture
def db(engine):
    """A session whose changes are rolled back after the test."""
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def records(db):
    """One row of each kind the constraint tests build on."""

    def add(row):
        db.add(row)
        db.flush()
        return row

    role = add(m.Role(name="student"))
    user = add(m.User(full_name="Test", email="a@example.test", password_hash="x", role_id=role.id))
    department = add(m.Department(name="Computer Science", code="CS"))
    student = add(m.Student(user_id=user.id, registration_number="R1", department_id=department.id,
                            admission_year=2025, current_semester=1))
    semester = add(m.Semester(name="Fall", academic_year="2026-2027",
                              start_date=date(2026, 9, 1), end_date=date(2027, 1, 15)))
    course = add(m.Course(course_code="CS101", course_name="Intro", department_id=department.id,
                          credit_hours=3, semester_number=1))
    enrollment = add(m.Enrollment(student_id=student.id, course_id=course.id, semester_id=semester.id))
    attendance = add(m.Attendance(student_id=student.id, course_id=course.id, semester_id=semester.id,
                                  attendance_date=date(2026, 10, 1), status="absent", marked_by=user.id))
    request = add(m.Request(student_id=student.id, request_type="attendance_correction",
                            description="d", attendance_id=attendance.id, course_id=course.id))
    add(m.Approval(request_id=request.id, reviewer_id=user.id, decision="approved"))
    add(m.AuditLog(actor_id=user.id, action="approve", entity_type="requests", entity_id=request.id))
    return SimpleNamespace(role=role, user=user, student=student, semester=semester, course=course,
                           enrollment=enrollment, attendance=attendance, request=request)
