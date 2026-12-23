"""Account management, for admins only."""

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import AuthUser, DbSession, require_roles
from app.schemas.user import UserCreate, UserOut, UserStatusUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_roles("admin"))])


def _out(user, role: str) -> UserOut:
    return UserOut(id=user.id, full_name=user.full_name, email=user.email, role=role, is_active=user.is_active)


@router.get("", response_model=list[UserOut])
def list_users(actor: AuthUser, db: DbSession, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return [_out(user, role) for user, role in user_service.list_users(db, actor, limit, offset)]


@router.post("", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, actor: AuthUser, db: DbSession):
    return _out(user_service.create_user(db, actor, data), data.role)


@router.patch("/{user_id}", response_model=UserOut)
def set_status(user_id: int, data: UserStatusUpdate, actor: AuthUser, db: DbSession):
    return _out(*user_service.set_active(db, actor, user_id, data.is_active))
