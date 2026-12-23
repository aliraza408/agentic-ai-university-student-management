"""Fee vouchers and payments."""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import Base, foreign_key, one_of


class FeeVoucher(Base):
    __tablename__ = "fee_vouchers"
    __table_args__ = (
        one_of("status", "unpaid", "partially_paid", "paid"),
        CheckConstraint("total_amount > 0", name="total_amount_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = foreign_key("students.id", index=True)
    semester_id: Mapped[int] = foreign_key("semesters.id")
    voucher_number: Mapped[str] = mapped_column(String(40), unique=True)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    due_date: Mapped[date]
    status: Mapped[str] = mapped_column(String(20), server_default="unpaid")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    voucher_id: Mapped[int] = foreign_key("fee_vouchers.id", index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    payment_date: Mapped[date]
    payment_method: Mapped[str] = mapped_column(String(30))
    reference_number: Mapped[str] = mapped_column(String(60), unique=True)
