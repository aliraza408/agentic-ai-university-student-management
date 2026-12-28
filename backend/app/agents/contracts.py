"""What every specialist agent hands back to the Supervisor."""

from typing import Any, Literal

from pydantic import BaseModel


class Source(BaseModel):
    title: str
    document_code: str
    section: str
    page: int


class AgentResult(BaseModel):
    status: Literal["ok", "partial", "unsupported"]
    agent: str
    intent: str
    message: str  # written by Python from the records, never by the model
    data: dict[str, Any] = {}
    sources: list[Source] = []
    requires_human_review: bool = False
