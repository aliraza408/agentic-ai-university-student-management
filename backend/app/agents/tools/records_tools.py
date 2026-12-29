"""The record lookups the agent may use. Each goes through a service, which checks permission."""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ServiceUnavailable
from app.agents.tools.common_tools import related_policy  # noqa: F401  (part of this agent's tools)
from app.core.permissions import CurrentUser
from app.rag.chunker import Chunk
from app.rag.retriever import retrieve
from app.services import academic_service, attendance_service, fee_service

# One finds the attendance figure, the other the examination condition that relies on it.
_ELIGIBILITY_QUESTIONS = ("What is the minimum attendance percentage?",
                          "What is the minimum attendance requirement for examination eligibility?")
_ELIGIBILITY_POLICIES = ("NUT-ACA-ATT-001", "NUT-ACA-EXE-002")


def profile(db: Session, user: CurrentUser, student_id: int):
    return academic_service.profile(db, user, student_id)


def registered_courses(db: Session, user: CurrentUser, student_id: int):
    return [row for row in academic_service.results(db, user, student_id) if row[2] == "registered"]


def attendance(db: Session, user: CurrentUser, student_id: int, course_code: str | None):
    rows = attendance_service.summary(db, user, student_id)
    if not course_code:
        return rows
    wanted = course_code.replace("-", "").replace(" ", "").upper()
    return [row for row in rows if row.course_code.upper() == wanted]


def fees(db: Session, user: CurrentUser, student_id: int):
    return fee_service.vouchers(db, user, student_id)


def payments(db: Session, user: CurrentUser, student_id: int):
    return fee_service.payments(db, user, student_id)


def eligibility_policy() -> list[Chunk]:
    """The policy passages behind the attendance rule; empty if they cannot be checked."""
    try:
        passages = [passage for question in _ELIGIBILITY_QUESTIONS for passage in retrieve(question)]
    except ServiceUnavailable:
        return []
    threshold = f"{get_settings().attendance_minimum_percent}%"
    stated = [p.chunk for p in passages
              if p.chunk.document_code == _ELIGIBILITY_POLICIES[0] and threshold in p.chunk.text]
    # The written rule is a better citation than a chart or a later table.
    stated.sort(key=lambda chunk: (chunk.picture, chunk.page))
    if not stated:  # the policy no longer states the figure the calculation uses
        return []
    found = {}
    for chunk in [*stated, *(p.chunk for p in passages)]:
        if chunk.document_code in _ELIGIBILITY_POLICIES:
            found.setdefault(chunk.document_code, chunk)
    return list(found.values())
