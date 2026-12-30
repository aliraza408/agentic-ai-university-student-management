"""Chat with the Supervisor, and questions sent straight to one agent."""

from uuid import UUID

from sqlalchemy.orm import Session

from app.agents.checkpointer import open_checkpointer
from app.agents.contracts import AgentResult
from app.agents.graphs import chat_graph
from app.agents.nodes import academic, records, request
from app.core import permissions
from app.core.permissions import CurrentUser
from app.repositories import chat_repository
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


NEW_CHAT = "New chat"


def _own_session(db: Session, user: CurrentUser, session_id: UUID):
    chat = chat_repository.get(db, session_id)
    permissions.require_chat_access(user, chat)
    return chat


def _config(session_id: UUID) -> dict:
    return {"configurable": {"thread_id": f"chat-{session_id}"}}


def create_session(db: Session, user: CurrentUser, title: str | None = None):
    chat = chat_repository.add(db, user.id, title or NEW_CHAT)
    db.commit()
    return chat


def list_sessions(db: Session, user: CurrentUser):
    return chat_repository.list_for_user(db, user.id)


def history(db: Session, user: CurrentUser, session_id: UUID) -> list[dict]:
    _own_session(db, user, session_id)
    with open_checkpointer() as saver:
        return chat_graph.build_graph(saver).get_state(_config(session_id)).values.get("messages", [])


def send(db: Session, user: CurrentUser, session_id: UUID, message: str) -> dict:
    chat = _own_session(db, user, session_id)
    context = chat_graph.ChatContext(db, user, str(session_id))
    with open_checkpointer() as saver:
        reply = chat_graph.build_graph(saver).invoke(
            {"question": message, "steps": None, "results": []}, _config(session_id), context=context)["reply"]
    for request_id in reply.pop("request_ids"):
        approval_service.open_review(db, user, request_id)
    if chat.title == NEW_CHAT:
        chat.title = message[:150]
        db.commit()
    return {"session_id": session_id, **reply}
