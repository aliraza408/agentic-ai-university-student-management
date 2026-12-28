"""State passed between the nodes of a graph."""

from typing import TypedDict

from app.agents.contracts import AgentResult


class RecordsState(TypedDict, total=False):
    question: str
    intent: str
    course_code: str | None
    result: AgentResult
