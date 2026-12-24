"""Finds the policy passages that answer a question."""

import re
from dataclasses import dataclass

from app.core.config import get_settings
from app.rag import vector_store
from app.rag.chunker import Chunk
from app.rag.embeddings import embed


# How the chunker names what was read from photos, logos and decorations.
SCENERY = ("Photo:", "Logo:", "Decoration:")
_ASKS_ABOUT_PICTURES = re.compile(r"\b(photo|photograph|picture|image|logo)s?\b", re.IGNORECASE)


@dataclass(frozen=True)
class Passage:
    chunk: Chunk
    score: float


def retrieve(question: str) -> list[Passage]:
    """An empty list means no policy covers the question well enough to cite."""
    settings = get_settings()
    vector = embed([question])[0]
    # A photo description matches loosely worded questions (a campus path for "bus routes"),
    # so it is offered only when the question is about a picture.
    about_pictures = _ASKS_ABOUT_PICTURES.search(question)

    def offered(chunk: Chunk) -> bool:
        return bool(about_pictures) or not chunk.section.startswith(SCENERY)

    with vector_store.connect() as client:
        name = settings.weaviate_collection
        # More than needed are fetched, so that passed-over photos do not use up places.
        found = [Passage(chunk, score)
                 for chunk, score in vector_store.nearest(client, name, vector, settings.retrieval_limit * 3)
                 if offered(chunk)]
        if not found or found[0].score < settings.retrieval_min_score:
            return []
        hits = [p for p in found if p.score >= settings.retrieval_support_score][:settings.retrieval_limit]
        # A chart or notice often answers a question that only the text beside it matches.
        chosen = {(p.chunk.filename, p.chunk.index): p for p in hits}
        for hit in hits:
            for chunk in vector_store.pictures_on_page(client, name, hit.chunk.document_code, hit.chunk.page):
                if offered(chunk):
                    chosen.setdefault((chunk.filename, chunk.index), Passage(chunk, hit.score))
    return list(chosen.values())
