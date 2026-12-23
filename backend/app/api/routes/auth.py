from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserOut
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: DbSession):
    return TokenResponse(access_token=user_service.login(db, data.email, data.password))


@router.get("/me", response_model=UserOut)
def me(user: AuthUser):
    return user
