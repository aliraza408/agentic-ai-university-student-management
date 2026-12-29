"""The academic lookups the agent may use. Each goes through a service, which checks permission."""

from sqlalchemy.orm import Session

from app.agents.tools import common_tools
from app.core.permissions import CurrentUser
from app.rag.chunker import Chunk
from app.services import academic_service

_PROBATION_POLICY = "NUT-ACA-PRO-009"  # academic standing is not reported


def related_policy(question: str) -> list[Chunk]:
    """Without sample tables, whose course codes and limits are not the records', or standing rules."""
    return [chunk for chunk in common_tools.related_policy(question)
            if chunk.document_code != _PROBATION_POLICY and "sample" not in chunk.section.lower()]


def results(db: Session, user: CurrentUser, student_id: int):
    return academic_service.results(db, user, student_id)


def gpa_summary(db: Session, user: CurrentUser, student_id: int):
    return academic_service.gpa_summary(db, user, student_id)


def prerequisite_check(db: Session, user: CurrentUser, student_id: int, course_code: str):
    return academic_service.prerequisite_check(db, user, student_id, course_code)
