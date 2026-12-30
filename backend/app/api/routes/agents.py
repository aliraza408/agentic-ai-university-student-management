"""One endpoint per specialist agent, until the Supervisor serves them all through chat."""

from fastapi import APIRouter

from app.agents.contracts import AgentResult
from app.api.dependencies import AuthUser, DbSession
from app.schemas.agent import AgentQuestion, RequestMessage
from app.services import chat_service

router = APIRouter(prefix="/agents", tags=["agents"])


@router.post("/student-records/query", response_model=AgentResult)
def ask_student_records(body: AgentQuestion, user: AuthUser, db: DbSession):
    return chat_service.ask_records_agent(db, user, body.question)


@router.post("/academic/query", response_model=AgentResult)
def ask_academic(body: AgentQuestion, user: AuthUser, db: DbSession):
    return chat_service.ask_academic_agent(db, user, body.question)


@router.post("/requests/query", response_model=AgentResult)
def ask_requests(body: RequestMessage, user: AuthUser, db: DbSession):
    return chat_service.ask_request_agent(db, user, body.question)
