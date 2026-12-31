from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class VoucherOut(BaseModel):
    voucher_number: str
    total_amount: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    due_date: date
    status: str


class PaymentOut(BaseModel):
    reference_number: str
    voucher_number: str
    amount: Decimal
    payment_method: str
    payment_date: date


class StudentVoucherOut(VoucherOut):
    student_id: int
    registration_number: str


class VoucherCreate(BaseModel):
    semester_id: int
    total_amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    due_date: date


class PaymentCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    payment_method: Literal["bank_deposit", "electronic"]
    reference_number: str = Field(min_length=3, max_length=60)
    payment_date: date


class FeeStudentOut(BaseModel):
    student_id: int
    registration_number: str
    full_name: str
