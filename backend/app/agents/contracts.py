"""What every specialist agent hands back to the Supervisor."""

from typing import Any, Literal

from pydantic import BaseModel


class Source(BaseModel):
    title: str
    document_code: str
    section: str
    page: int


class AgentResult(BaseModel):
    status: Literal["ok", "partial", "unsupported", "needs_confirmation"]
    agent: str
    intent: str
    message: str
    data: dict[str, Any] = {}
    sources: list[Source] = []
    requires_human_review: bool = False
