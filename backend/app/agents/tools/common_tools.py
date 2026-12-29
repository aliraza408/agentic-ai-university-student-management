"""Lookups every specialist agent needs."""

import re

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, PermissionDenied, ServiceUnavailable
from app.core.permissions import CurrentUser
from app.rag.chunker import Chunk
from app.rag.retriever import retrieve
from app.repositories import student_repository
from app.services import academic_service

_REGISTRATION = re.compile(r"\bFA\d{2}-[A-Z]+-\d{3}\b", re.IGNORECASE)


def target_student(db: Session, user: CurrentUser, question: str) -> int | None:
    """Whose records the question is about: the number it quotes, otherwise the user's own.

    Matched by code, not by the model. The services then check that the user may see them.
    None means a staff member did not say which student.
    """
    quoted = _REGISTRATION.search(question)
    if not quoted:
        return academic_service.own_student_id(db, user) if user.role == "student" else None
    student = student_repository.get_by_registration(db, quoted.group().upper())
    if student:
        return student.id
    # Only an admin learns that no such student exists.
    raise NotFoundError("Student not found") if user.role == "admin" else PermissionDenied()


def registration_number(db: Session, student_id: int) -> str:
    """Labels a reply about another student. Call only after a permission check has passed."""
    return student_repository.get(db, student_id).registration_number


def related_policy(question: str) -> list[Chunk]:
    """Passages that may help explain the answer; none if search is unavailable."""
    try:
        return [passage.chunk for passage in retrieve(question)][:3]
    except ServiceUnavailable:
        return []
