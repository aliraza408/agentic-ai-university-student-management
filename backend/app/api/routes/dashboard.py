"""Dashboard totals."""

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.dashboard import AdminDashboardOut
from app.services import dashboard_service

router = APIRouter(tags=["dashboard"])


@router.get("/admin/dashboard", response_model=AdminDashboardOut)
def admin_dashboard(user: AuthUser, db: DbSession):
    return dashboard_service.admin_totals(db, user)
