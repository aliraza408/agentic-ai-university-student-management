"""Splits a policy into passages that follow its sections.

The embedding model reads at most 256 word pieces, so passages stay short and
each one is embedded with its document and section names.
"""

import re
from dataclasses import dataclass

from app.rag.loader import Document

MAX_WORDS = 120
MAX_TITLE_WORDS = 10
BULLET = "\x7f"

# Page furniture repeated on every page.
_NOISE = re.compile(r"^(NUT \| .* \| Fictional.*|\d+|Shared rules: .*)$")
# The handbook names each page's section in its footer.
_FOOTER = re.compile(r"^\d+\s+.*Student Handbook.*· Fictional (.+)$")
_NUMBER = re.compile(r"^\d\d ")
# Cross-references and a table of contents answer nothing and crowd search results.
_SKIPPED = {"See also", "Contents"}


@dataclass(frozen=True)
class Chunk:
    document_code: str
    title: str
    version: str
    filename: str
    section: str
    page: int
    index: int
    text: str
    picture: bool = False  # read from a picture, drawing or scan

    @property
    def embedding_text(self) -> str:
        return f"{self.title}. {self.section}.\n{self.text}"


_ACRONYMS = re.compile(r"\b(ai|cgpa|gpa|faqs)\b", re.IGNORECASE)


def _heading(text: str) -> str:
    return _ACRONYMS.sub(lambda m: "FAQs" if m[0].lower() == "faqs" else m[0].upper(), text.capitalize())


def _lines(page: str):
    return [line.strip() for line in page.splitlines()
            if line.strip() and not _NOISE.match(line.strip())]


def _sections(document: Document):
    """Yields (section, page, lines), following the headings or the page footer."""
    section, start, lines = "Document details", 1, []
    for number, page in enumerate(document.pages, start=1):
        found = _lines(page)
        footer = next((m for m in map(_FOOTER.match, found) if m), None)
        headings = document.headings[number - 1] if document.headings else frozenset()
        if footer:
            if lines:
                yield section, start, lines
            # Each sub-heading of the page starts a passage of its own, named after both.
            name, lines = footer[1], []
            for line in found:
                if _FOOTER.match(line) or _NUMBER.match(line):
                    continue
                if line in headings:
                    if lines:
                        yield name, number, lines
                    repeats = line.lower().startswith(footer[1].lower())
                    name, lines = line if repeats else f"{footer[1]}: {line}", []
                else:
                    lines.append(line)
            if lines:
                yield name, number, lines
            lines = []
            continue
        for line in found:
            if line in headings:
                if lines:
                    yield section, start, lines
                section, start, lines = _NUMBER.sub("", line), number, []
            else:
                if not lines:
                    start = number
                lines.append(line)
    if lines:
        yield section, start, lines


def _units(lines: list[str]):
    """Keeps each bullet whole; every other line (such as a table row) stands alone."""
    bullet: list[str] = []
    for line in lines:
        if line.startswith(BULLET):
            if bullet:
                yield " ".join(bullet)
            bullet = ["-", line.lstrip(BULLET).strip()]
        elif bullet and not bullet[-1].endswith((".", "?", ":")):
            bullet.append(line)
        else:
            if bullet:
                yield " ".join(bullet)
                bullet = []
            yield line
    if bullet:
        yield " ".join(bullet)


def _split(unit: str):
    words = unit.split()
    if len(words) <= MAX_WORDS:
        yield unit
        return
    for start in range(0, len(words), MAX_WORDS):
        yield " ".join(words[start:start + MAX_WORDS])


def _pack(units):
    passage, words = [], 0
    for unit in (part for whole in units for part in _split(whole)):
        size = len(unit.split())
        if passage and words + size > MAX_WORDS:
            yield "\n".join(passage)
            passage, words = [], 0
        passage.append(unit)
        words += size
    if passage:
        yield "\n".join(passage)


def _visual_sections(kind: str, content: str):
    """Names a picture's text by its first line, and splits it at lines in capitals."""
    first, *rest = [line.strip() for line in content.splitlines() if line.strip()]
    if not rest and ". " in first:  # a description written as one paragraph
        first, remainder = first.split(". ", 1)
        rest = [remainder]
    # Gemini sometimes labels the title itself ("Chart: ..."), whatever kind it reported.
    name = re.sub(r"^(chart|diagram):\s*", "", first.split("|")[-1].strip(), flags=re.IGNORECASE)
    words = name.split()
    if len(words) > MAX_TITLE_WORDS:  # no title of its own: keep every word as content
        rest = [first, *rest]
        name = re.split(r" \(|, | - ", " ".join(words[:MAX_TITLE_WORDS]))[0]
    title = _heading(name)
    if kind not in ("notice", "form", "table", "page"):
        # Says that the words are a description, not the document's own text.
        title = f"{kind.capitalize()}: {title}"
    heading, lines = "", []
    for line in rest:
        if line.isupper() and ":" not in line:
            if lines:
                yield f"{title}: {heading}" if heading else title, lines
            heading, lines = line.lower(), []
        else:
            lines.append(line)
    yield f"{title}: {heading}" if heading else title, lines or [first]


def chunk_document(document: Document, visuals: list = ()) -> list[Chunk]:
    """`visuals` is what was read from pictures, drawings and scanned pages."""
    # A chart's own text comes out jumbled, so its reading replaces it when there is one.
    drawn = {visual.page for visual in visuals if visual.kind in ("chart", "diagram")}
    sections = [(name, page, lines, False) for name, page, lines in _sections(document)
                if name not in _SKIPPED and not (name.startswith("Chart:") and page in drawn)]
    # A layout without headings or footers is split page by page instead.
    if all(name == "Document details" for name, *_ in sections):
        sections = [(f"Page {number}", number, lines, False)
                    for number, page in enumerate(document.pages, start=1)
                    if (lines := _lines(page))]
    sections += [(name, visual.page, lines, True) for visual in visuals
                 for name, lines in _visual_sections(visual.kind, visual.text)]
    chunks: list[Chunk] = []
    for section, page, lines, picture in sections:
        for text in _pack(_units(lines)):
            chunks.append(Chunk(document.code, document.title, document.version, document.filename,
                                section, page, len(chunks), text,
                                picture))
    return chunks
