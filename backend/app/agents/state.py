"""State passed between the nodes of a graph."""

from typing import TypedDict

from app.agents.contracts import AgentResult
from app.rag.chunker import Chunk


class AgentState(TypedDict, total=False):
    question: str
    intent: str
    course_code: str | None
    facts: list[str]  # records the writer may use, already checked and calculated
    passages: list[Chunk]
    data: dict
    request_type: str  # the request being prepared
    details: dict  # its inputs, as plain values so the pause can be saved
    summary: str  # what the student is asked to confirm
    confirmed: bool
    remembers: bool  # the question came from a chat, which keeps earlier messages
    result: AgentResult
