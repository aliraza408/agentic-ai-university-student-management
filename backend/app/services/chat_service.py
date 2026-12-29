"""Questions answered by the agents."""

from sqlalchemy.orm import Session

from app.agents.contracts import AgentResult
from app.agents.nodes import academic, records
from app.core.permissions import CurrentUser


def ask_records_agent(db: Session, user: CurrentUser, question: str) -> AgentResult:
    return records.run(db, user, question)


def ask_academic_agent(db: Session, user: CurrentUser, question: str) -> AgentResult:
    return academic.run(db, user, question)
