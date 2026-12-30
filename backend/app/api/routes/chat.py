"""Chat with the Supervisor."""

from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.chat import ChatReply, MessageIn, MessageOut, SessionIn, SessionOut
from app.services import chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/sessions", response_model=SessionOut, status_code=201)
def create_session(user: AuthUser, db: DbSession, body: SessionIn | None = None):
    return chat_service.create_session(db, user, body.title if body else None)


@router.get("/sessions", response_model=list[SessionOut])
def sessions(user: AuthUser, db: DbSession):
    return chat_service.list_sessions(db, user)


@router.get("/sessions/{session_id}/messages", response_model=list[MessageOut])
def messages(session_id: UUID, user: AuthUser, db: DbSession):
    return chat_service.history(db, user, session_id)


@router.post("/sessions/{session_id}/messages", response_model=ChatReply)
def send(session_id: UUID, body: MessageIn, user: AuthUser, db: DbSession):
    return chat_service.send(db, user, session_id, body.message)
