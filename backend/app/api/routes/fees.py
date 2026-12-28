"""Fee vouchers."""

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.fee import PaymentOut, VoucherOut
from app.services import academic_service, fee_service

router = APIRouter(tags=["fees"])


def _vouchers(rows) -> list[VoucherOut]:
    return [VoucherOut(voucher_number=v.voucher_number, total_amount=v.total_amount, paid_amount=paid,
                       outstanding_amount=v.total_amount - paid, due_date=v.due_date, status=v.status)
            for v, paid in rows]


@router.get("/students/me/fees", response_model=list[VoucherOut])
def my_fees(user: AuthUser, db: DbSession):
    return _vouchers(fee_service.vouchers(db, user, academic_service.own_student_id(db, user)))


@router.get("/students/{student_id}/fees", response_model=list[VoucherOut])
def fees(student_id: int, user: AuthUser, db: DbSession):
    return _vouchers(fee_service.vouchers(db, user, student_id))


def _payments(rows) -> list[PaymentOut]:
    return [PaymentOut(reference_number=p.reference_number, voucher_number=voucher, amount=p.amount,
                       payment_method=p.payment_method, payment_date=p.payment_date) for p, voucher in rows]


@router.get("/students/me/payments", response_model=list[PaymentOut])
def my_payments(user: AuthUser, db: DbSession):
    return _payments(fee_service.payments(db, user, academic_service.own_student_id(db, user)))


@router.get("/students/{student_id}/payments", response_model=list[PaymentOut])
def payments(student_id: int, user: AuthUser, db: DbSession):
    return _payments(fee_service.payments(db, user, student_id))
