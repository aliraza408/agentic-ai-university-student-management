from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class Reason(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class AttendanceCorrectionIn(Reason):
    course_code: str
    date: date
    requested_status: Literal["present", "excused"] = "present"


class InstallmentIn(BaseModel):
    amount: Decimal = Field(gt=0, decimal_places=2)
    due_date: date


class FeeInstallmentIn(Reason):
    voucher_number: str | None = None
    count: int | None = None  # equal parts, when no schedule is given
    installments: list[InstallmentIn] | None = None


class PrerequisiteExceptionIn(Reason):
    course_code: str


class DecisionIn(BaseModel):
    decision: Literal["approved", "rejected"]
    comments: str | None = Field(None, max_length=1000)


class RequestOut(BaseModel):
    id: int
    request_type: str
    status: str
    registration_number: str
    description: str
    course_code: str | None
    voucher_number: str | None
    attendance_date: date | None
    details: dict
    decision_comments: str | None
    created_at: datetime
