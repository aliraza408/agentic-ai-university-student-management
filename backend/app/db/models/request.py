"""Student requests of every type, and the decisions on them."""

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import Base, foreign_key, one_of, timestamp

REQUEST_TYPES = ("attendance_correction", "fee_installment", "prerequisite_exception")


class Request(Base):
    __tablename__ = "requests"
    __table_args__ = (
        one_of("request_type", *REQUEST_TYPES),
        one_of("status", "pending", "approved", "rejected"),
        # Each type must point at the record it is about.
        CheckConstraint(
            "(request_type <> 'attendance_correction' OR "
            "(attendance_id IS NOT NULL AND course_id IS NOT NULL)) AND "
            "(request_type <> 'fee_installment' OR voucher_id IS NOT NULL) AND "
            "(request_type <> 'prerequisite_exception' OR course_id IS NOT NULL)",
            name="has_linked_record",
        ),
        Index(None, "status", "request_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = foreign_key("students.id", index=True)
    request_type: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text)
    request_data: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'"))
    status: Mapped[str] = mapped_column(String(10), server_default="pending")
    attendance_id: Mapped[int | None] = foreign_key("attendance.id")
    course_id: Mapped[int | None] = foreign_key("courses.id")
    voucher_id: Mapped[int | None] = foreign_key("fee_vouchers.id")
    thread_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    created_at: Mapped[datetime] = timestamp()
    updated_at: Mapped[datetime] = timestamp(onupdate=text("now()"))


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (one_of("decision", "approved", "rejected"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = foreign_key("requests.id", unique=True)
    reviewer_id: Mapped[int] = foreign_key("users.id", index=True)
    decision: Mapped[str] = mapped_column(String(10))
    comments: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime] = timestamp()
