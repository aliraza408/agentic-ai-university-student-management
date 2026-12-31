"""University-wide totals, for admins only."""

from datetime import date

from sqlalchemy.orm import Session

from app.core.exceptions import PermissionDenied
from app.core.permissions import CurrentUser
from app.db.models.user import ROLE_NAMES
from app.repositories import dashboard_repository as repository

REQUEST_TYPES = ("attendance_correction", "fee_installment", "prerequisite_exception")


def admin_totals(db: Session, user: CurrentUser) -> dict:
    if user.role != "admin":
        raise PermissionDenied()
    counts = {role: (total, active) for role, total, active in repository.users_by_role(db)}
    departments = repository.students_by_department(db)
    pending = repository.pending_requests_by_type(db)
    billed, paid, overdue = repository.fee_totals(db, date.today())
    return {
        "users": [{"role": role, "total": counts.get(role, (0, 0))[0], "active": counts.get(role, (0, 0))[1]}
                  for role in ROLE_NAMES],
        "departments": len(departments),
        "courses": repository.course_count(db),
        "students_by_department": [{"department": code, "students": number} for code, number in departments],
        "pending_requests": {kind: pending.get(kind, 0) for kind in REQUEST_TYPES},
        "fees": {"billed": billed, "paid": paid, "outstanding": billed - paid, "overdue": overdue},
    }
