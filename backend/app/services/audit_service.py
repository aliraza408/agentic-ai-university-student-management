"""Record sensitive actions in the same transaction as the change."""

from sqlalchemy.orm import Session

from app.repositories import audit_repository


def record(db: Session, actor_id: int, action: str, entity_type: str, entity_id: int,
           old_values: dict | None = None, new_values: dict | None = None) -> None:
    audit_repository.add(db, actor_id=actor_id, action=action, entity_type=entity_type,
                         entity_id=entity_id, old_values=old_values, new_values=new_values)
