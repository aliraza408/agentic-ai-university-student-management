"""Splits a policy into passages that follow its sections.

The embedding model reads at most 256 word pieces, so passages stay short and
each one is embedded with its document and section names.
"""

import re
from dataclasses import dataclass

from app.rag.loader import Document

MAX_WORDS = 120
BULLET = "\x7f"

# Page furniture repeated on every page.
_NOISE = re.compile(
    r"^(NUT\s+\|\s+CONTROLLED SAMPLE PUBLICATION.*|NUT\s+/\s+STUDENT AFFAIRS STUDENT HANDBOOK.*"
    r"|CONTROLLED SAMPLE PUBLICATION\s+\|.*|Tables in this section are illustrative test data.*"
    r"|conditions\.)$")
_NUMBERED = re.compile(r"^(?:0\d|1\d) (?:/ )?([A-Z].+)$")
_NAMED = ("Policy at a glance", "Governance and interpretation", "Key terms and controlled vocabulary",
          "Policy requirements", "Operational schedules and decision controls",
          "Process and responsibility matrix", "System implementation notes",
          "Records, exceptions and audit requirements", "Related documents and controlled forms",
          "Document approval and revision history", "Visual appendix and reference material")
# The same administrative wording appears in every document, so indexing it
# would fill search results with text that answers nothing.
_SKIPPED = {"Governance and interpretation", "System implementation notes",
            "Records, exceptions and audit requirements", "Related documents and controlled forms",
            "Document approval and revision history", "Visual appendix and reference material"}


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

    @property
    def embedding_text(self) -> str:
        return f"{self.title}. {self.section}.\n{self.text}"


_ACRONYMS = re.compile(r"\b(ai|cgpa|gpa|faqs)\b", re.IGNORECASE)


def _heading(text: str) -> str:
    return _ACRONYMS.sub(lambda m: "FAQs" if m[0].lower() == "faqs" else m[0].upper(), text.capitalize())


def _sections(document: Document):
    """Yields (section, page, lines). The cover and document control are left out."""
    section, start, lines, wrapped = None, 0, [], False
    for number, page in enumerate(document.pages, start=1):
        for raw in page.splitlines():
            line = raw.strip()
            if not line or _NOISE.match(line):
                continue
            numbered = _NUMBERED.match(line)
            # A long heading wraps onto a second line, also in capitals.
            if section and not lines and wrapped and line.isupper():
                section = _heading(f"{section} {line}")
                wrapped = False
                continue
            wrapped = bool(numbered) and line.isupper()
            if line in _NAMED or numbered:
                if section and lines:
                    yield section, start, lines
                section = _heading(numbered.group(1)) if numbered else line
                start, lines = number, []
            elif section:
                lines.append(line)
    if section and lines:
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
    title = _heading(first.split("|")[-1].strip())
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
    sections = [s for s in _sections(document) if s[0] not in _SKIPPED]
    if not sections:
        # A layout without the expected headings is split page by page instead.
        sections = [(f"Page {number}", number, lines)
                    for number, page in enumerate(document.pages, start=1)
                    if (lines := [line.strip() for line in page.splitlines()
                                  if line.strip() and not _NOISE.match(line.strip())])]
    sections += [(name, visual.page, lines) for visual in visuals
                 for name, lines in _visual_sections(visual.kind, visual.text)]
    chunks: list[Chunk] = []
    for section, page, lines in sections:
        for text in _pack(_units(lines)):
            chunks.append(Chunk(document.code, document.title, document.version, document.filename,
                                section, page, len(chunks), text))
    return chunks
