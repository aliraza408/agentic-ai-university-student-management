"""Sign-in and account management."""

from functools import lru_cache

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError, NotFoundError, PermissionDenied
from app.core.permissions import CurrentUser
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.db import models as m
from app.repositories import user_repository
from app.schemas.user import UserCreate
from app.services import audit_service


@lru_cache
def _dummy_hash() -> str:
    return hash_password("no such account")


def login(db: Session, email: str, password: str) -> str:
    user = user_repository.get_by_email(db, email)
    # Verify even for an unknown email, so response time does not reveal which emails exist.
    valid = verify_password(password, user.password_hash if user else _dummy_hash())
    if not (user and valid and user.is_active):
        raise AuthenticationError("Incorrect email or password")
    return create_access_token(user.id)


def user_from_token(db: Session, token: str) -> CurrentUser:
    user_id = decode_access_token(token)
    found = user_repository.get_with_role(db, user_id) if user_id is not None else None
    if not found or not found[0].is_active:
        raise AuthenticationError("Invalid or expired token")
    user, role = found
    return CurrentUser(id=user.id, full_name=user.full_name, email=user.email, role=role)


def _require_admin(actor: CurrentUser) -> None:
    if actor.role != "admin":
        raise PermissionDenied()


def list_users(db: Session, actor: CurrentUser, limit: int, offset: int, role: str | None = None):
    _require_admin(actor)
    return user_repository.list_with_details(db, limit, offset, role)


def own_details(db: Session, user: CurrentUser):
    """The signed-in user's own row, with their student, teacher and department records."""
    return user_repository.list_with_details(db, 1, 0, user_id=user.id)[0]


def create_user(db: Session, actor: CurrentUser, data: UserCreate) -> m.User:
    _require_admin(actor)
    if user_repository.get_by_email(db, data.email):
        raise ConflictError("That email is already registered")
    department = None
    if data.department_id is not None:
        department = user_repository.get_department(db, data.department_id)
        if not department:
            raise NotFoundError("Department not found")
    try:
        user = m.User(full_name=data.full_name, email=data.email.lower(),
                      password_hash=hash_password(data.password),
                      role_id=user_repository.get_role(db, data.role).id)
        db.add(user)
        db.flush()
        if data.role == "student":
            db.add(m.Student(user_id=user.id, department_id=department.id,
                             registration_number=data.registration_number,
                             admission_year=data.admission_year, current_semester=data.current_semester))
        elif data.role == "teacher":
            db.add(m.Teacher(user_id=user.id, department_id=department.id, designation=data.designation))
        elif data.role == "hod":
            if department.hod_user_id is not None:
                raise ConflictError("That department already has a HOD")
            department.hod_user_id = user.id
        audit_service.record(db, actor.id, "user_created", "users", user.id, new_values={"role": data.role})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError("Email or registration number is already in use")
    except ConflictError:
        db.rollback()
        raise
    return user


def set_active(db: Session, actor: CurrentUser, user_id: int, is_active: bool) -> tuple[m.User, str]:
    _require_admin(actor)
    if user_id == actor.id and not is_active:
        raise ConflictError("You cannot deactivate your own account")
    found = user_repository.get_with_role(db, user_id)
    if not found:
        raise NotFoundError("User not found")
    user, role = found
    if user.is_active != is_active:
        audit_service.record(db, actor.id, "user_status_changed", "users", user.id,
                             old_values={"is_active": user.is_active}, new_values={"is_active": is_active})
        user.is_active = is_active
        db.commit()
    return user, role
