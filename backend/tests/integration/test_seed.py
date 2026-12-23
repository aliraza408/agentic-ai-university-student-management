"""The sample data meets the assignment minimums and can be loaded twice."""

from sqlalchemy import func, select

from app.db import models as m
from scripts.seed_database import seed


def counts(db):
    return {name: db.scalar(select(func.count()).select_from(table))
            for name, table in m.Base.metadata.tables.items()}


def test_seed_meets_minimums_and_is_repeatable(db):
    seed(db, "test-password")
    first = counts(db)
    seed(db, "test-password")
    assert counts(db) == first

    users_by_role = dict(db.execute(
        select(m.Role.name, func.count()).join(m.User, m.User.role_id == m.Role.id).group_by(m.Role.name)
    ).all())
    assert users_by_role == {"student": 30, "teacher": 5, "hod": 1, "finance_officer": 1, "admin": 1}
    assert first["departments"] == 3
    assert first["courses"] >= 10
    assert first["semesters"] >= 2
    for table in ("enrollments", "results", "attendance", "fee_vouchers", "payments",
                  "requests", "approvals", "audit_logs"):
        assert first[table] > 0, table
