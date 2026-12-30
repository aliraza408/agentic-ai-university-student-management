from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.agents.contracts import Source


class SessionIn(BaseModel):
    title: str | None = Field(None, max_length=150)


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    created_at: datetime


class MessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=500)


class MessageOut(BaseModel):
    role: str
    content: str


class Handoff(BaseModel):
    agent: str
    intent: str
    status: str


class ChatReply(BaseModel):
    session_id: UUID
    message: str
    status: str
    handoffs: list[Handoff]
    sources: list[Source]
    requires_human_review: bool
