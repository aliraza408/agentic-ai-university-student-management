"""Pictures, drawings and scanned pages are all sent to be read, once."""

import pytest
from PIL import Image as Picture

from app.rag import image_text
from app.rag.loader import load_documents


@pytest.fixture
def asked(monkeypatch):
    """Stands in for Gemini and records what it was asked to read."""
    calls = []

    def fake(instructions, png):
        assert png.startswith(b"\x89PNG")
        calls.append(instructions)
        return image_text.Reading(kind="diagram", text=f"Reading {len(calls)}\nStep one")

    monkeypatch.setattr(image_text, "_ask", fake)
    return calls


def write_pdf(path, content: bytes):
    """A one-page PDF with the given drawing instructions."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Contents 4 0 R "
               b"/Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content),
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    body, offsets = b"%PDF-1.4\n", []
    for number, item in enumerate(objects, start=1):
        offsets.append(len(body))
        body += b"%d 0 obj\n%s\nendobj\n" % (number, item)
    table = b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    path.write_bytes(body + b"xref\n0 6\n0000000000 65535 f \n%strailer\n<< /Size 6 /Root 1 0 R >>\n"
                     b"startxref\n%d\n%%%%EOF" % (table, len(body)))


def text(words: int) -> bytes:
    return b"BT /F1 8 Tf 10 280 Td (%s) Tj ET" % b" ".join([b"word"] * words)


def read(directory):
    return image_text.read_visuals(load_documents(directory), directory, directory / "readings.json")


def test_a_scanned_page_is_read_whole(tmp_path, asked):
    Picture.new("RGB", (200, 200), "white").save(tmp_path / "scan.pdf")
    found = read(tmp_path)
    assert asked == [image_text.SCAN] and found["scan.pdf"][0].page == 1


def test_a_diagram_drawn_into_a_page_is_read(tmp_path, asked):
    write_pdf(tmp_path / "drawn.pdf", text(30) + b" 20 20 80 40 re S 100 40 m 200 40 l S")
    assert [v.text for v in read(tmp_path)["drawn.pdf"]] == ["Reading 1\nStep one"]
    assert asked == [image_text.DRAWING]


def test_a_page_of_plain_text_needs_no_model(tmp_path, asked):
    write_pdf(tmp_path / "plain.pdf", text(30))
    assert read(tmp_path) == {} and asked == []


def test_saved_readings_are_reused(tmp_path, asked):
    Picture.new("CMYK", (200, 200)).save(tmp_path / "scan.pdf")
    assert read(tmp_path) == read(tmp_path) and len(asked) == 1
