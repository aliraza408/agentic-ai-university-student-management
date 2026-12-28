"""Fee records behind a permission check."""

from sqlalchemy.orm import Session

from app.core import permissions
from app.core.exceptions import NotFoundError
from app.core.permissions import CurrentUser
from app.repositories import fee_repository, student_repository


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
