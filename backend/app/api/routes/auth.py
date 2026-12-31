from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import MeOut
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: DbSession):
    return TokenResponse(access_token=user_service.login(db, data.email, data.password))


@router.get("/me", response_model=MeOut)
def me(user: AuthUser, db: DbSession):
    _, _, student, _, department = user_service.own_details(db, user)
    return MeOut(id=user.id, full_name=user.full_name, email=user.email, role=user.role,
                 student_id=student and student.id, department_id=department and department.id,
                 department_name=department and department.name)
