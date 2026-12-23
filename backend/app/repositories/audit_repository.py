"""Writes to the append-only audit log."""

from sqlalchemy.orm import Session

from app.db import models as m


def add(db: Session, **values) -> None:
    db.add(m.AuditLog(**values))
