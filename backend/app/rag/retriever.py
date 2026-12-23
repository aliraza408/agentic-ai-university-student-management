"""Finds the policy passages that answer a question."""

from dataclasses import dataclass

from app.core.config import get_settings
from app.rag import vector_store
from app.rag.chunker import Chunk
from app.rag.embeddings import embed


@dataclass(frozen=True)
class Passage:
    chunk: Chunk
    score: float


def retrieve(question: str) -> list[Passage]:
    """An empty list means no policy covers the question well enough to cite."""
    settings = get_settings()
    vector = embed([question])[0]
    with vector_store.connect() as client:
        found = vector_store.nearest(client, settings.weaviate_collection, vector, settings.retrieval_limit)
    return [Passage(chunk, score) for chunk, score in found if score >= settings.retrieval_min_score]
