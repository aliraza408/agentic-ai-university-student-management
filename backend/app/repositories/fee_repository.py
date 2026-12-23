"""Queries for fee vouchers and payments."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import models as m


def vouchers_with_paid(db: Session, student_id: int):
    paid = (select(m.Payment.voucher_id, func.sum(m.Payment.amount).label("paid"))
            .group_by(m.Payment.voucher_id).subquery())
    query = (select(m.FeeVoucher, func.coalesce(paid.c.paid, 0))
             .outerjoin(paid, paid.c.voucher_id == m.FeeVoucher.id)
             .where(m.FeeVoucher.student_id == student_id)
             .order_by(m.FeeVoucher.due_date))
    return list(db.execute(query))
