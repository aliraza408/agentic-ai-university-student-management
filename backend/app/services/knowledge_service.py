"""Policy search and answers, open to signed-in users; rebuilding the index is for admins."""

from sqlalchemy.orm import Session

from app.core.exceptions import PermissionDenied
from app.core.permissions import CurrentUser
from app.rag import answerer, ingestion, retriever
from app.services import audit_service

NOT_FOUND_MESSAGE = ("No university policy could be found that answers this. "
                     "Please contact the relevant office.")


def search(question: str) -> list[retriever.Passage]:
    return retriever.retrieve(question)


def query(question: str) -> answerer.Answer | None:
    return answerer.answer(question, retriever.retrieve(question))


def ingest(db: Session, user: CurrentUser) -> dict[str, int]:
    if user.role != "admin":
        raise PermissionDenied()
    counts = ingestion.ingest()
    audit_service.record(db, user.id, "ingest", "policy_documents", 0,
                         new_values={"documents": len(counts), "passages": sum(counts.values())})
    db.commit()
    return counts
