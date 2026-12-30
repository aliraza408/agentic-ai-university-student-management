"""Questions answered by the agents."""

from sqlalchemy.orm import Session

from app.agents.contracts import AgentResult
from app.agents.nodes import academic, records, request
from app.core.permissions import CurrentUser
from app.services import approval_service


def ask_records_agent(db: Session, user: CurrentUser, question: str) -> AgentResult:
    return records.run(db, user, question)


def ask_academic_agent(db: Session, user: CurrentUser, question: str) -> AgentResult:
    return academic.run(db, user, question)


def ask_request_agent(db: Session, user: CurrentUser, question: str) -> AgentResult:
    result = request.run(db, user, question)
    if "request_id" in result.data:
        approval_service.open_review(db, user, result.data["request_id"])
    return result
