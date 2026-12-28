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


def payments_for_student(db: Session, student_id: int) -> list[tuple[m.Payment, str]]:
    """Each payment with the number of the voucher it was made against, oldest first."""
    query = (select(m.Payment, m.FeeVoucher.voucher_number)
             .join(m.FeeVoucher, m.FeeVoucher.id == m.Payment.voucher_id)
             .where(m.FeeVoucher.student_id == student_id)
             .order_by(m.Payment.payment_date, m.Payment.reference_number))
    return list(db.execute(query))
