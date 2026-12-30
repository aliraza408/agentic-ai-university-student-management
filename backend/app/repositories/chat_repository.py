"""Queries for chat sessions. Their messages are kept by the chat graph's checkpointer."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models as m


def add(db: Session, user_id: int, title: str) -> m.ChatSession:
    chat = m.ChatSession(user_id=user_id, title=title)
    db.add(chat)
    db.flush()
    return chat


def get(db: Session, session_id: UUID) -> m.ChatSession | None:
    return db.get(m.ChatSession, session_id)


def list_for_user(db: Session, user_id: int) -> list[m.ChatSession]:
    query = select(m.ChatSession).where(m.ChatSession.user_id == user_id)
    return list(db.scalars(query.order_by(m.ChatSession.created_at.desc())))
