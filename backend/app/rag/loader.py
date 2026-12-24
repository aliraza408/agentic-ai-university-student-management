"""Reads policy PDFs: text and pictures per page, plus the details used to cite them."""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

_CODE = re.compile(r"NUT-[A-Z]+-[A-Z]+-\d{3}")
_VERSION = re.compile(r"Version (\d+\.\d+)", re.IGNORECASE)
# Each policy page is headed "NUT | Title | code | ...".
_TITLE = re.compile(r"^NUT \| (.+?) \| NUT-", re.MULTILINE)
# A heading is a short line set larger than the body text of its page.
_HEADING_RATIO = 1.05
_HEADING_WORDS = 12


@dataclass(frozen=True)
class Image:
    page: int
    png: bytes


@dataclass(frozen=True)
class Document:
    code: str
    title: str
    version: str
    filename: str
    pages: tuple[str, ...]
    images: tuple[Image, ...]
    headings: tuple[frozenset[str], ...] = ()


def _png(picture) -> bytes:
    """PDFs hold pictures in many formats (fax scans, JPEG 2000, CMYK); Gemini gets PNG."""
    if picture.mode not in ("1", "L", "RGB", "RGBA"):
        picture = picture.convert("RGBA")
    buffer = BytesIO()
    picture.save(buffer, "PNG")
    return buffer.getvalue()


def _text(value: str) -> str:
    # Some fonts store "ff" and "fi" as one character, which would not match a search.
    return unicodedata.normalize("NFKC", value)


def _read_page(page) -> tuple[str, frozenset[str]]:
    """The page's text, and which of its lines are headings."""
    runs = []  # (text, size on the page, bold); some fonts deliver one letter at a time

    def visit(text, matrix, text_matrix, font, size):
        bold = "Bold" in (font or {}).get("/BaseFont", "")
        runs.append((text, round(size * abs(text_matrix[0] or 1), 1), bold))

    text = page.extract_text(visitor_text=visit) or ""
    sizes = Counter()
    for run, size, _ in runs:
        sizes[size] += len(run.strip())
    body = sizes.most_common(1)[0][0] if sizes else 0

    headings, line = set(), []
    for run, size, bold in [*runs, ("\n", 0, False)]:
        for number, part in enumerate(run.split("\n")):
            if number:  # a line has ended
                words = "".join(piece for piece, _, _ in line).strip()
                styles = [(s, b) for piece, s, b in line if piece.strip()]
                if words and styles and len(words.split()) <= _HEADING_WORDS and not words.endswith("."):
                    larger = all(s > body * _HEADING_RATIO for s, _ in styles)
                    # A bold question, as in an FAQ, heads its answer at any size.
                    if larger or (words.endswith("?") and all(b for _, b in styles)):
                        headings.add(_text(words))
                line = []
            line.append((part, size, bold))
    return _text(text), frozenset(headings)


def load_document(path: Path) -> Document:
    reader = PdfReader(path)
    pages, headings = zip(*(_read_page(page) for page in reader.pages))
    images = tuple(Image(number, _png(image.image))
                   for number, page in enumerate(reader.pages, start=1) for image in page.images)
    text = "\n".join(pages)
    code, version, title = _CODE.search(text), _VERSION.search(text), _TITLE.search(text)
    return Document(
        code=code.group() if code else path.stem,
        title=title.group(1) if title else path.stem,
        version=version.group(1) if version else "",
        filename=path.name,
        pages=pages,
        images=images,
        headings=headings,
    )


def load_documents(directory: Path) -> list[Document]:
    return [load_document(path) for path in sorted(directory.glob("*.pdf"))]
