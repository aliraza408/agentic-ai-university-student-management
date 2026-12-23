from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class VoucherOut(BaseModel):
    voucher_number: str
    total_amount: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    due_date: date
    status: str
