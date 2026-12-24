"""The policy documents are read and split as the retriever expects."""

from pathlib import Path

import pytest

from app.core.config import get_settings
from app.rag.chunker import chunk_document
from app.rag.loader import load_documents


@pytest.fixture(scope="module")
def documents():
    return load_documents(Path(get_settings().policy_documents_dir))


@pytest.fixture(scope="module")
def chunks(documents):
    return [chunk for document in documents for chunk in chunk_document(document)]


def test_every_document_has_its_own_citation_details(documents):
    assert len(documents) == 15
    assert len({document.code for document in documents}) == 15
    assert all(document.code.startswith("NUT-") and document.version for document in documents)


def test_repeated_administrative_text_is_not_indexed(chunks):
    text = " ".join(chunk.text for chunk in chunks)
    assert "Student Information System (SIS) must apply deterministic validation" not in text
    assert "CONTROLLED SAMPLE PUBLICATION" not in text


def test_tables_keep_their_rows(chunks):
    grades = [c.text for c in chunks if c.document_code == "NUT-ACA-GRD-007" and "Letter grade" in c.text]
    assert grades and "A 85–100 4.00" in grades[0].splitlines()


def test_passages_fit_the_embedding_model(chunks):
    from app.rag.embeddings import get_model

    model = get_model()
    longest = max(len(model.tokenizer(chunk.embedding_text)["input_ids"]) for chunk in chunks)
    assert longest <= model.max_seq_length


def test_a_picture_notice_is_split_by_its_headings(documents):
    handbook = next(d for d in documents if d.code == "NUT-STU-HBK-010")
    notice = "LIBRARY NOTICE\nOPENING HOURS\nFriday: 8 to 8\nQUIET ZONE\nLevel 2"
    added = [c for c in chunk_document(handbook, [(6, notice)]) if c.section.startswith("Library notice")]
    assert [(c.section, c.page, c.text) for c in added] == [
        ("Library notice: opening hours", 6, "Friday: 8 to 8"), ("Library notice: quiet zone", 6, "Level 2")]
