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


_WORD = re.compile(r"[a-z0-9]+")
_COMMON = frozenset("a an and are at be by can do does for from how i if in is it me my of on or should the there this to "
                    "was what when where which who why will with you your".split())


@dataclass(frozen=True)
class Passage:
    chunk: Chunk
    score: float


def _words(text: str) -> set[str]:
    return set(_WORD.findall(text.lower())) - _COMMON


def _keywords(question: str) -> str:
    """What BM25 should match. Words like "can" and "my" would favour any passage that asks a question."""
    kept = [word for word in re.findall(r"[A-Za-z0-9]+", question)
            if word == "IT" or word.lower() not in _COMMON]
    return " ".join(kept) or question


def _holds_every_word(question: str, passages: list[Passage]) -> bool:
    """An exact match, such as a form code, counts even when the meaning search scores it low."""
    wanted = _words(question)
    return len(wanted) > 1 and any(wanted <= _words(f"{p.chunk.section} {p.chunk.text}") for p in passages)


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
        wide = settings.retrieval_limit * 3
        closest = next((score for chunk, score in vector_store.nearest(client, name, vector, wide)
                        if offered(chunk)), 0)
        hits = [Passage(chunk, score) for chunk, score in
                vector_store.hybrid(client, name, _keywords(question), vector, settings.retrieval_alpha, wide)
                if offered(chunk)][:settings.retrieval_limit]
        if closest < settings.retrieval_min_score and not _holds_every_word(question, hits):
            return []
        # A chart or notice often answers a question that only the text beside it matches.
        chosen = {(p.chunk.filename, p.chunk.index): p for p in hits}
        for hit in hits:
            for chunk in vector_store.pictures_on_page(client, name, hit.chunk.document_code, hit.chunk.page):
                if offered(chunk):
                    chosen.setdefault((chunk.filename, chunk.index), Passage(chunk, hit.score))
    return list(chosen.values())
