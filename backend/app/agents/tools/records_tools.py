"""The record lookups the agent may use. Each goes through a service, which checks permission."""

import re

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, PermissionDenied, ServiceUnavailable
from app.core.permissions import CurrentUser
from app.rag.chunker import Chunk
from app.rag.retriever import retrieve
from app.repositories import student_repository
from app.services import academic_service, attendance_service, fee_service

_REGISTRATION = re.compile(r"\bFA\d{2}-[A-Z]+-\d{3}\b", re.IGNORECASE)
# One finds the attendance figure, the other the examination condition that relies on it.
_ELIGIBILITY_QUESTIONS = ("What is the minimum attendance percentage?",
                          "What is the minimum attendance requirement for examination eligibility?")
_ELIGIBILITY_POLICIES = ("NUT-ACA-ATT-001", "NUT-ACA-EXE-002")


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


def related_policy(question: str) -> list[Chunk]:
    """Passages that may help explain the answer; none if search is unavailable."""
    try:
        return [passage.chunk for passage in retrieve(question)][:3]
    except ServiceUnavailable:
        return []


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
