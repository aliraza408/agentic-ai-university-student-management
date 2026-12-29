"""State passed between the nodes of a graph."""

from typing import TypedDict

from app.agents.contracts import AgentResult
from app.rag.chunker import Chunk


class RecordsState(TypedDict, total=False):
    question: str
    intent: str
    course_code: str | None
    facts: list[str]  # records the writer may use, already checked and calculated
    passages: list[Chunk]
    data: dict
    result: AgentResult
