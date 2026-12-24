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


def _pack(units):
    passage, words = [], 0
    for unit in units:
        size = len(unit.split())
        if passage and words + size > MAX_WORDS:
            yield "\n".join(passage)
            passage, words = [], 0
        passage.append(unit)
        words += size
    if passage:
        yield "\n".join(passage)


def _notice_sections(notice: str):
    """Splits a notice at its headings (lines in capitals), so each topic is found on its own."""
    title, heading, lines = "", "", []
    for line in filter(None, (raw.strip() for raw in notice.splitlines())):
        if line.isupper() and ":" not in line:
            if not title:
                title = _heading(line.split("|")[-1].strip())
                continue
            if lines:
                yield f"{title}: {heading}" if heading else title, lines
            heading, lines = line.lower(), []
        else:
            lines.append(line)
    if lines:
        yield f"{title}: {heading}" if heading else title or "Notice", lines


def chunk_document(document: Document, notices: list[tuple[int, str]] = ()) -> list[Chunk]:
    """`notices` is the (page, text) read from the document's pictures."""
    chunks: list[Chunk] = []
    for section, page, lines in _sections(document):
        if section in _SKIPPED:
            continue
        for text in _pack(_units(lines)):
            chunks.append(Chunk(document.code, document.title, document.version, document.filename,
                                section, page, len(chunks), text))
    for page, notice in notices:
        for section, lines in _notice_sections(notice):
            for text in _pack(lines):
                chunks.append(Chunk(document.code, document.title, document.version, document.filename,
                                    section, page, len(chunks), text))
    return chunks
