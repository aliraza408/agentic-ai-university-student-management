"""The policy documents are read and split as the retriever expects."""

from pathlib import Path

import pytest

from app.core.config import get_settings
from app.rag.chunker import MAX_WORDS, chunk_document
from app.rag.image_text import Visual
from app.rag.loader import Document, load_documents


@pytest.fixture(scope="module")
def documents():
    return load_documents(Path(get_settings().policy_documents_dir))


@pytest.fixture(scope="module")
def chunks(documents):
    return [chunk for document in documents for chunk in chunk_document(document)]


def test_every_document_has_its_own_citation_details(documents):
    assert len(documents) == 16
    assert len({document.code for document in documents}) == 16
    assert all(document.code.startswith("NUT-") and document.version for document in documents)


def test_page_furniture_is_not_indexed(chunks):
    text = " ".join(chunk.text for chunk in chunks)
    assert "| Fictional" not in text and "Shared rules:" not in text
    assert "NUT Student Handbook 2026" not in text
    assert not any(chunk.section == "See also" for chunk in chunks)


def test_passages_are_named_by_their_headings(chunks):
    sections = {(c.document_code, c.section) for c in chunks}
    assert ("NUT-ACA-ATT-001", "Status, calculation and minimum") in sections
    assert ("NUT-ACA-ATT-001", "Attendance bands (sample)") in sections
    assert ("NUT-STU-HBK-026", "Code of conduct: Not permitted") in sections
    assert ("NUT-STU-FAQ-015", "How do I apply for leave?") in sections


def test_joined_letters_are_separated(chunks):
    assert any("Student Help Desk" in c.text and "Office" in c.text for c in chunks)
    assert not any("\ufb00" in c.text or "\ufb01" in c.text for c in chunks)


def test_tables_keep_their_rows(chunks):
    grades = [c.text for c in chunks if c.document_code == "NUT-ACA-GRD-007" and "Letter grade" in c.text]
    assert grades and "A 85–100 4.00" in grades[0].splitlines()


def test_passages_fit_the_embedding_model(chunks):
    from app.rag.embeddings import get_model

    model = get_model()
    longest = max(len(model.tokenizer(chunk.embedding_text)["input_ids"]) for chunk in chunks)
    assert longest <= model.max_seq_length


def test_a_picture_notice_is_split_by_its_headings(documents):
    handbook = next(d for d in documents if d.code == "NUT-STU-HBK-026")
    notice = "LIBRARY NOTICE\nOPENING HOURS\nFriday: 8 to 8\nQUIET ZONE\nLevel 2"
    added = [c for c in chunk_document(handbook, [Visual(6, "notice", notice)]) if c.section.startswith("Library notice")]
    assert [(c.section, c.page, c.text) for c in added] == [
        ("Library notice: opening hours", 6, "Friday: 8 to 8"), ("Library notice: quiet zone", 6, "Level 2")]


def test_a_chart_is_marked_as_a_description(documents):
    chunks = chunk_document(documents[0], [Visual(2, "chart", "Pass rates\nPhysics 80%")])
    assert [c.text for c in chunks if c.section == "Chart: Pass rates"] == ["Physics 80%"]


def test_a_one_paragraph_description_is_named_by_its_first_sentence(documents):
    chunks = chunk_document(documents[0], [Visual(1, "photo", "A lab. Students build a robot.")])
    assert [c.text for c in chunks if c.section == "Photo: A lab"] == ["Students build a robot."]


def test_a_chart_reading_replaces_the_jumbled_chart_text(documents):
    attendance = next(d for d in documents if d.code == "NUT-ACA-ATT-001")
    assert "Chart: Attendance bands" in {c.section for c in chunk_document(attendance)}
    read = chunk_document(attendance, [Visual(2, "chart", "Chart: Attendance bands\nMeets: 75 to 100")])
    assert [c.text for c in read if c.section == "Chart: Attendance bands"] == ["Meets: 75 to 100"]


def test_a_reading_without_a_short_title_keeps_all_its_words(documents):
    reading = "Chart: Campus map (not to scale) the diagram shows four blocks and a main gate"
    added = chunk_document(documents[0], [Visual(1, "diagram", reading)])[-1]
    assert added.section == "Diagram: Campus map" and added.text == reading


def test_an_unfamiliar_layout_is_still_split():
    pages = ("Parking rules\nStaff park in zone B.", " ".join(["word"] * 500))
    chunks = chunk_document(Document("X", "Parking", "1.0", "parking.pdf", pages, ()))
    assert {c.section for c in chunks} == {"Page 1", "Page 2"}
    assert "Staff park in zone B." in chunks[0].text
    assert all(len(c.text.split()) <= MAX_WORDS for c in chunks)
