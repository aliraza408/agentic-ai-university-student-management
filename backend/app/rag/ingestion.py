"""Loads the policy documents into the vector store."""

from pathlib import Path

from app.core.config import get_settings
from app.rag import vector_store
from app.rag.chunker import chunk_document
from app.rag.embeddings import embed
from app.rag.image_text import read_visuals
from app.rag.loader import load_documents


def ingest() -> dict[str, int]:
    """Returns the number of passages stored for each file."""
    settings = get_settings()
    directory = Path(settings.policy_documents_dir)
    documents = load_documents(directory)
    if not documents:
        raise FileNotFoundError(f"No PDF files in {settings.policy_documents_dir}")
    visuals = read_visuals(documents, directory, Path(settings.picture_readings_file))
    chunked = {document.filename: chunk_document(document, visuals.get(document.filename, []))
               for document in documents}
    empty = [name for name, chunks in chunked.items() if not chunks]
    if empty:
        raise ValueError(f"No text could be read from: {', '.join(empty)}")
    chunks = [chunk for group in chunked.values() for chunk in group]
    vectors = embed([chunk.embedding_text for chunk in chunks])
    with vector_store.connect() as client:
        vector_store.replace_all(client, settings.weaviate_collection, chunks, vectors)
    return {name: len(group) for name, group in chunked.items()}
