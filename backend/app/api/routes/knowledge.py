"""Policy knowledge base."""

from dataclasses import asdict

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.knowledge import AnswerOut, IngestOut, PassageOut, SearchIn, SearchOut
from app.services import knowledge_service

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _passage(found) -> PassageOut:
    return PassageOut(**asdict(found.chunk), score=round(found.score, 3))


@router.post("/query", response_model=AnswerOut)
def query(body: SearchIn, user: AuthUser):
    result = knowledge_service.query(body.question)
    if result is None:
        return AnswerOut(answered=False, answer=knowledge_service.NOT_FOUND_MESSAGE, sources=[])
    return AnswerOut(answered=True, answer=result.text, sources=[_passage(p) for p in result.passages])


@router.post("/search", response_model=SearchOut)
def search(body: SearchIn, user: AuthUser):
    passages = [_passage(found) for found in knowledge_service.search(body.question)]
    return SearchOut(found=bool(passages), passages=passages,
                     message="" if passages else knowledge_service.NOT_FOUND_MESSAGE)


@router.post("/ingest", response_model=IngestOut)
def ingest(user: AuthUser, db: DbSession):
    counts = knowledge_service.ingest(db, user)
    return IngestOut(documents=len(counts), passages=sum(counts.values()))
