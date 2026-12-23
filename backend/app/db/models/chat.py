"""Chat sessions owned by a user."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import Base, foreign_key, timestamp


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    # A random ID, so session IDs cannot be guessed.
    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[int] = foreign_key("users.id", index=True)
    title: Mapped[str] = mapped_column(String(150))
    created_at: Mapped[datetime] = timestamp()
