"""The database itself must refuse invalid data."""

from datetime import date

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError

from app.db import models as m


def test_all_17_tables_exist(engine):
    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables == set(m.Base.metadata.tables)
    assert len(tables) == 17


def test_migration_matches_models(engine):
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, m.Base.metadata) == []


INVALID_ROWS = {
    "unknown role": lambda r: m.Role(name="guest"),
    "same email in other case": lambda r: m.User(
        full_name="B", email="A@example.test", password_hash="x", role_id=r.role.id),
    "duplicate enrollment": lambda r: m.Enrollment(
        student_id=r.student.id, course_id=r.course.id, semester_id=r.semester.id),
    "duplicate attendance date": lambda r: m.Attendance(
        student_id=r.student.id, course_id=r.course.id, semester_id=r.semester.id,
        attendance_date=date(2026, 10, 1), status="present", marked_by=r.user.id),
    "passed result without marks": lambda r: m.Result(
        enrollment_id=r.enrollment.id, result_status="pass"),
    "installment without voucher": lambda r: m.Request(
        student_id=r.student.id, request_type="fee_installment", description="d"),
    "second approval": lambda r: m.Approval(
        request_id=r.request.id, reviewer_id=r.user.id, decision="rejected"),
    "enrollment for missing student": lambda r: m.Enrollment(
        student_id=999999, course_id=r.course.id, semester_id=r.semester.id),
}


@pytest.mark.parametrize("build", INVALID_ROWS.values(), ids=INVALID_ROWS.keys())
def test_invalid_row_is_refused(db, records, build):
    db.add(build(records))
    with pytest.raises(DBAPIError):
        db.flush()


@pytest.mark.parametrize("statement", [
    "UPDATE courses SET prerequisite_course_ids = ARRAY[id]",
    "UPDATE audit_logs SET action = 'changed'",
    "DELETE FROM audit_logs",
], ids=["course as own prerequisite", "audit update", "audit delete"])
def test_invalid_change_is_refused(db, records, statement):
    with pytest.raises(DBAPIError):
        db.execute(text(statement))
