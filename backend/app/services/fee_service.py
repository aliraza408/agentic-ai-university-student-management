"""Fee records behind a permission check.

Vouchers and payments are only added, never edited or deleted (Fee Payment Policy NUT-FIN-FEE-003).
A payment recorded here is a simulation: no money moves.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core import permissions
from app.core.exceptions import ConflictError, NotFoundError, RuleError
from app.core.permissions import CurrentUser
from app.repositories import (attendance_repository, fee_repository, request_repository,
                              student_repository)
from app.services import audit_service


def vouchers(db: Session, user: CurrentUser, student_id: int):
    permissions.require_fee_access(db, user, student_id)
    if not student_repository.get(db, student_id):
        raise NotFoundError("Student not found")
    return fee_repository.vouchers_with_paid(db, student_id)


def payments(db: Session, user: CurrentUser, student_id: int):
    permissions.require_fee_access(db, user, student_id)
    if not student_repository.get(db, student_id):
        raise NotFoundError("Student not found")
    return fee_repository.payments_for_student(db, student_id)


def all_vouchers(db: Session, user: CurrentUser, outstanding_only: bool = False):
    permissions.require_fee_overview(user)
    return [row for row in fee_repository.all_vouchers(db)
            if not outstanding_only or row[0].total_amount > row[1]]


def create_voucher(db: Session, user: CurrentUser, student_id: int, semester_id: int,
                   total_amount: Decimal, due_date: date):
    """Returns the voucher and the amount paid on it."""
    permissions.require_fee_management(user)
    if not student_repository.get(db, student_id):
        raise NotFoundError("Student not found")
    if not attendance_repository.get_semester(db, semester_id):
        raise NotFoundError("Semester not found")
    if due_date < date.today():
        raise RuleError("The due date cannot be in the past")
    request_repository.lock_student(db, student_id)  # one number at a time per student
    number = fee_repository.count_for_semester(db, student_id, semester_id) + 1
    voucher = fee_repository.add_voucher(
        db, student_id=student_id, semester_id=semester_id, total_amount=total_amount, due_date=due_date,
        voucher_number=f"FV-{semester_id}-{student_id:04d}-{number}")
    audit_service.record(db, user.id, "voucher_created", "fee_vouchers", voucher.id,
                         new_values={"voucher_number": voucher.voucher_number,
                                     "total_amount": f"{total_amount:.2f}", "due_date": due_date.isoformat()})
    db.commit()
    return voucher, Decimal(0)


def record_payment(db: Session, user: CurrentUser, voucher_number: str, amount: Decimal,
                   payment_method: str, reference_number: str, payment_date: date):
    """Records a verified payment and brings the voucher's status up to date."""
    permissions.require_fee_management(user)
    voucher = fee_repository.get_voucher(db, voucher_number, lock=True)
    if not voucher:
        raise NotFoundError("Voucher not found")
    if payment_date > date.today():
        raise RuleError("A payment cannot be dated in the future")
    if fee_repository.reference_used(db, reference_number):
        raise ConflictError("A payment with this reference number is already recorded")
    outstanding = voucher.total_amount - fee_repository.paid_total(db, voucher.id)
    if amount > outstanding:
        raise RuleError(f"Only PKR {outstanding:,.2f} is owed on this voucher. "
                        "An excess payment is handled under the Fee Refund Policy.")
    payment = fee_repository.add_payment(
        db, voucher_id=voucher.id, amount=amount, payment_method=payment_method,
        reference_number=reference_number, payment_date=payment_date)
    old = voucher.status
    voucher.status = "paid" if amount == outstanding else "partially_paid"
    audit_service.record(db, user.id, "payment_recorded", "payments", payment.id,
                         old_values={"voucher_status": old},
                         new_values={"voucher_number": voucher.voucher_number, "amount": f"{amount:.2f}",
                                     "reference_number": reference_number, "voucher_status": voucher.status})
    db.commit()
    return payment, voucher.voucher_number


def students(db: Session, user: CurrentUser):
    """Who a voucher can be issued to: names and registration numbers only."""
    permissions.require_fee_overview(user)
    return student_repository.list_all(db)
