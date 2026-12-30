"""What the Request Management Agent may do. Each goes through the request service."""

from datetime import date

from sqlalchemy.orm import Session

from app.core.permissions import CurrentUser
from app.services import request_service


def _inputs(details: dict) -> dict:
    """Saved details are plain values; the service takes a date."""
    return {**details, "day": date.fromisoformat(details["day"])} if "day" in details else dict(details)


def prepare(db: Session, user: CurrentUser, request_type: str, details: dict):
    """Checks every rule and writes nothing."""
    return request_service.PREPARE[request_type](db, user, **_inputs(details))


def submit(db: Session, user: CurrentUser, request_type: str, details: dict, reason: str, summary: str):
    return request_service.submit(db, user, request_type, reason, summary, **_inputs(details))


def my_requests(db: Session, user: CurrentUser):
    return request_service.list_requests(db, user)
