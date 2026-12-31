"""Fee vouchers."""

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.fee import FeeStudentOut, PaymentCreate, PaymentOut, StudentVoucherOut, VoucherCreate, VoucherOut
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


@router.get("/fee-vouchers", response_model=list[StudentVoucherOut])
def all_vouchers(user: AuthUser, db: DbSession, outstanding_only: bool = False):
    rows = fee_service.all_vouchers(db, user, outstanding_only)
    return [StudentVoucherOut(**_vouchers([(v, paid)])[0].model_dump(), student_id=v.student_id,
                              registration_number=number) for v, paid, number in rows]


@router.post("/students/{student_id}/fee-vouchers", response_model=VoucherOut, status_code=201)
def create_voucher(student_id: int, body: VoucherCreate, user: AuthUser, db: DbSession):
    return _vouchers([fee_service.create_voucher(db, user, student_id, **body.model_dump())])[0]


@router.post("/fee-vouchers/{voucher_number}/payments", response_model=PaymentOut, status_code=201)
def record_payment(voucher_number: str, body: PaymentCreate, user: AuthUser, db: DbSession):
    return _payments([fee_service.record_payment(db, user, voucher_number, **body.model_dump())])[0]


@router.get("/fee-students", response_model=list[FeeStudentOut])
def fee_students(user: AuthUser, db: DbSession):
    return [FeeStudentOut(student_id=s.id, registration_number=s.registration_number, full_name=name)
            for s, name in fee_service.students(db, user)]
