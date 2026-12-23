"""Sentence-transformers embeddings, computed on this machine."""

from functools import lru_cache

from app.core.config import get_settings


@lru_cache
def get_model():
    from sentence_transformers import SentenceTransformer  # slow to import

    return SentenceTransformer(get_settings().embedding_model)


def embed(texts: list[str]) -> list[list[float]]:
    return get_model().encode(texts, normalize_embeddings=True).tolist()
