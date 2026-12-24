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
    with vector_store.connect() as client:
        found = vector_store.nearest(client, settings.weaviate_collection, vector, settings.retrieval_limit)
    # A photo description matches loosely worded questions (a campus path for "bus routes"),
    # so it is offered only when the question is about a picture.
    about_pictures = _ASKS_ABOUT_PICTURES.search(question)
    return [Passage(chunk, score) for chunk, score in found
            if score >= settings.retrieval_min_score
            and (about_pictures or not chunk.section.startswith(SCENERY))]
