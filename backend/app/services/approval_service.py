"""Starting and resuming the human review of a request.

Attendance corrections go through the approval graph. Other requests are decided directly.
"""

import logging

import psycopg
from langgraph.types import Command
from sqlalchemy.orm import Session

from app.agents.checkpointer import open_checkpointer
from app.agents.common import Context
from app.agents.graphs.approval_graph import build_graph
from app.core.permissions import CurrentUser
from app.services import request_service

logger = logging.getLogger(__name__)


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def _pause(graph, saver, context: Context, request_id: int, thread_id: str) -> None:
    saver.delete_thread(thread_id)
    graph.invoke({"request_id": request_id}, _config(thread_id), context=context)


def open_review(db: Session, user: CurrentUser, request_id: int) -> None:
    """Called once a request is saved: an attendance correction now waits for a reviewer."""
    thread_id = request_service.start_review(db, request_id)
    if not thread_id:
        return
    try:
        with open_checkpointer() as saver:
            _pause(build_graph(saver), saver, Context(db, user), request_id, thread_id)
    except psycopg.Error:
        # The request is already saved; the pause is created when a reviewer decides.
        logger.warning("Could not pause the review of request %s", request_id)


def decide(db: Session, user: CurrentUser, request_id: int, decision: str, comments: str | None):
    """Refuses a decision that is not allowed before the paused graph is touched."""
    request_type = request_service.check_decision(db, user, request_id, decision, comments)
    if request_type != "attendance_correction":
        return request_service.decide(db, user, request_id, decision, comments)
    thread_id = request_service.start_review(db, request_id)
    context = Context(db, user)
    with open_checkpointer() as saver:
        graph = build_graph(saver)
        if graph.get_state(_config(thread_id)).next != ("human_review",):
            _pause(graph, saver, context, request_id, thread_id)  # never paused, or a failed attempt
        graph.invoke(Command(resume={"decision": decision, "comments": comments}), _config(thread_id),
                     context=context)
    return request_service.get_request(db, user, request_id)
