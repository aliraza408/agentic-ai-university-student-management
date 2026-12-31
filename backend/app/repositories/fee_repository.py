"""Queries for fee vouchers and payments."""

from decimal import Decimal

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


def get_voucher(db: Session, voucher_number: str, lock: bool = False) -> m.FeeVoucher | None:
    """`lock` holds the voucher until the transaction ends, so two payments cannot cross."""
    query = select(m.FeeVoucher).where(func.upper(m.FeeVoucher.voucher_number) == voucher_number.upper())
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return db.scalar(query)


def paid_total(db: Session, voucher_id: int) -> Decimal:
    query = select(func.coalesce(func.sum(m.Payment.amount), 0)).where(m.Payment.voucher_id == voucher_id)
    return db.scalar(query)


def all_vouchers(db: Session) -> list[tuple[m.FeeVoucher, Decimal, str]]:
    """Every voucher with the amount paid and the student's registration number."""
    paid = (select(m.Payment.voucher_id, func.sum(m.Payment.amount).label("paid"))
            .group_by(m.Payment.voucher_id).subquery())
    query = (select(m.FeeVoucher, func.coalesce(paid.c.paid, 0), m.Student.registration_number)
             .join(m.Student, m.Student.id == m.FeeVoucher.student_id)
             .outerjoin(paid, paid.c.voucher_id == m.FeeVoucher.id)
             .order_by(m.FeeVoucher.due_date, m.Student.registration_number))
    return list(db.execute(query))


def count_for_semester(db: Session, student_id: int, semester_id: int) -> int:
    query = select(func.count()).select_from(m.FeeVoucher).where(
        m.FeeVoucher.student_id == student_id, m.FeeVoucher.semester_id == semester_id)
    return db.scalar(query)


def reference_used(db: Session, reference_number: str) -> bool:
    query = select(m.Payment.id).where(m.Payment.reference_number == reference_number)
    return db.scalar(query) is not None


def add_voucher(db: Session, **values) -> m.FeeVoucher:
    voucher = m.FeeVoucher(**values)
    db.add(voucher)
    db.flush()
    return voucher


def add_payment(db: Session, **values) -> m.Payment:
    payment = m.Payment(**values)
    db.add(payment)
    db.flush()
    return payment
