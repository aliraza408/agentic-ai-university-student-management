"""Reads policy PDFs: text and pictures per page, plus the details used to cite them."""

import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

_CODE = re.compile(r"NUT-[A-Z]+-[A-Z]+-\d{3}")
_VERSION = re.compile(r"VERSION (\d+\.\d+)")
# The cover prints the title, then a category, on the lines after the university name.
_TITLE = re.compile(
    r"TECHNOLOGY / [^\n]*\n(.*?)(?:ACADEMIC REGULATIONS|FACULTY & DEPARTMENT|EXAMINATIONS & ASSESSMENT"
    r"|FINANCE & STUDENT ACCOUNTS|STUDENT EXPERIENCE|ACADEMIC YEAR)", re.DOTALL)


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


def _png(picture) -> bytes:
    """PDFs hold pictures in many formats (fax scans, JPEG 2000, CMYK); Gemini gets PNG."""
    if picture.mode not in ("1", "L", "RGB", "RGBA"):
        picture = picture.convert("RGBA")
    buffer = BytesIO()
    picture.save(buffer, "PNG")
    return buffer.getvalue()


def load_document(path: Path) -> Document:
    reader = PdfReader(path)
    pages = tuple(page.extract_text() or "" for page in reader.pages)
    images = tuple(Image(number, _png(image.image))
                   for number, page in enumerate(reader.pages, start=1) for image in page.images)
    cover = "\n".join(pages[:2])
    code, version, title = _CODE.search(cover), _VERSION.search(cover), _TITLE.search(cover)
    return Document(
        code=code.group() if code else path.stem,
        title=" ".join(title.group(1).split()).title().replace("Faqs", "FAQs").replace(" And ", " and ")
        if title else path.stem.title(),
        version=version.group(1) if version else "",
        filename=path.name,
        pages=pages,
        images=images,
    )


def load_documents(directory: Path) -> list[Document]:
    return [load_document(path) for path in sorted(directory.glob("*.pdf"))]
