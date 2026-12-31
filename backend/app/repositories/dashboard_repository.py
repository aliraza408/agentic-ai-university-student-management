"""Counts for the admin dashboard."""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m


def users_by_role(db: Session) -> list[tuple[str, int, int]]:
    """(role, accounts, active accounts)."""
    query = (select(m.Role.name, func.count(m.User.id), func.count(m.User.id).filter(m.User.is_active))
             .outerjoin(m.User, m.User.role_id == m.Role.id)
             .group_by(m.Role.name))
    return [tuple(row) for row in db.execute(query)]


def students_by_department(db: Session) -> list[tuple[str, int]]:
    query = (select(m.Department.code, func.count(m.Student.id))
             .outerjoin(m.Student, m.Student.department_id == m.Department.id)
             .group_by(m.Department.id).order_by(m.Department.id))
    return [tuple(row) for row in db.execute(query)]


def course_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(m.Course))


def pending_requests_by_type(db: Session) -> dict[str, int]:
    query = (select(m.Request.request_type, func.count()).where(m.Request.status == "pending")
             .group_by(m.Request.request_type))
    return dict(db.execute(query).all())


def fee_totals(db: Session, today: date) -> tuple[Decimal, Decimal, Decimal]:
    """(billed, paid, overdue): overdue is what is still owed after the due date."""
    paid = (select(m.Payment.voucher_id, func.sum(m.Payment.amount).label("paid"))
            .group_by(m.Payment.voucher_id).subquery())
    owed = m.FeeVoucher.total_amount - func.coalesce(paid.c.paid, 0)
    query = (select(func.coalesce(func.sum(m.FeeVoucher.total_amount), 0),
                    func.coalesce(func.sum(paid.c.paid), 0),
                    func.coalesce(func.sum(owed).filter(m.FeeVoucher.due_date < today), 0))
             .outerjoin(paid, paid.c.voucher_id == m.FeeVoucher.id))
    return tuple(db.execute(query).one())
