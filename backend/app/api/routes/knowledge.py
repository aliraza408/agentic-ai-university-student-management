"""Policy knowledge base."""

from dataclasses import asdict

from fastapi import APIRouter

from app.api.dependencies import AuthUser, DbSession
from app.schemas.knowledge import IngestOut, PassageOut, SearchIn, SearchOut
from app.services import knowledge_service

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


@router.post("/search", response_model=SearchOut)
def search(body: SearchIn, user: AuthUser):
    passages = [PassageOut(**asdict(found.chunk), score=round(found.score, 3))
                for found in knowledge_service.search(body.question)]
    return SearchOut(found=bool(passages), passages=passages,
                     message="" if passages else knowledge_service.NOT_FOUND_MESSAGE)


@router.post("/ingest", response_model=IngestOut)
def ingest(user: AuthUser, db: DbSession):
    counts = knowledge_service.ingest(db, user)
    return IngestOut(documents=len(counts), passages=sum(counts.values()))
