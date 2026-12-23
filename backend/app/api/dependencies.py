"""Database session and the signed-in user for every protected route."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, PermissionDenied
from app.core.permissions import CurrentUser
from app.db.session import get_session
from app.services import user_service

bearer = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_session)]


def get_current_user(
    db: DbSession, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> CurrentUser:
    if credentials is None:
        raise AuthenticationError()
    return user_service.user_from_token(db, credentials.credentials)


AuthUser = Annotated[CurrentUser, Depends(get_current_user)]


def require_roles(*allowed: str):
    def checker(user: AuthUser) -> CurrentUser:
        if user.role not in allowed:
            raise PermissionDenied()
        return user

    return checker
