"""Turn a PDF into numbered lines the model can cite and code can check.

Digital PDFs (most CAQM orders) are read with pypdf. Any page with no text
layer (a scan) is sent to Amazon Textract, one page at a time, using the
synchronous DetectDocumentText API, which accepts single-page PDFs.
"""

from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass, field

from pypdf import PdfReader, PdfWriter

log = logging.getLogger(__name__)

MIN_TEXT_CHARS = 40  # fewer than this on a page => treat as scanned


@dataclass
class Page:
    number: int
    lines: list[str]
    source: str = "pdf_text"  # or "textract"

    def numbered(self) -> str:
        return "\n".join(f"[p{self.number} L{i}] {line}" for i, line in enumerate(self.lines, start=1))


@dataclass
class Document:
    doc_id: str
    pages: list[Page] = field(default_factory=list)

    def page(self, number: int) -> Page | None:
        for p in self.pages:
            if p.number == number:
                return p
        return None

    def numbered(self) -> str:
        return "\n".join(p.numbered() for p in self.pages)

    def stats(self) -> dict:
        return {
            "pages": len(self.pages),
            "lines": sum(len(p.lines) for p in self.pages),
            "textract_pages": [p.number for p in self.pages if p.source == "textract"],
            "unreadable_pages": [p.number for p in self.pages if p.source == "unreadable"],
        }

    def to_dict(self) -> dict:
        return {"doc_id": self.doc_id, "pages": [{"number": p.number, "source": p.source, "lines": p.lines} for p in self.pages]}

    @classmethod
    def from_dict(cls, d: dict) -> "Document":
        return cls(d["doc_id"], [Page(p["number"], p["lines"], p.get("source", "pdf_text")) for p in d["pages"]])


def _clean_lines(text: str) -> list[str]:
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"[ \t\u00a0]+", " ", raw).strip()
        if line:
            lines.append(line)
    return lines


def _single_page_pdf(reader: PdfReader, index: int) -> bytes:
    writer = PdfWriter()
    writer.add_page(reader.pages[index])
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _textract_lines(textract_client, page_pdf: bytes) -> list[str]:
    resp = textract_client.detect_document_text(Document={"Bytes": page_pdf})
    blocks = [b for b in resp.get("Blocks", []) if b.get("BlockType") == "LINE"]
    # Textract returns lines in reading order for simple layouts; sort top-to-bottom to be safe.
    blocks.sort(key=lambda b: (round(b["Geometry"]["BoundingBox"]["Top"], 3), b["Geometry"]["BoundingBox"]["Left"]))
    return _clean_lines("\n".join(b["Text"] for b in blocks))


def load_pdf(doc_id: str, pdf_bytes: bytes, textract_client=None) -> Document:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    doc = Document(doc_id)
    for i, pdf_page in enumerate(reader.pages):
        text = pdf_page.extract_text() or ""
        lines = _clean_lines(text)
        source = "pdf_text"
        if sum(len(l) for l in lines) < MIN_TEXT_CHARS and textract_client is not None:
            log.info("page %s has no text layer; using Textract", i + 1)
            try:
                lines = _textract_lines(textract_client, _single_page_pdf(reader, i))
                source = "textract"
            except Exception as e:  # e.g. Textract not available on this account's plan
                log.warning("Textract failed on page %s (%s); page left empty", i + 1, e)
                source = "unreadable"
        doc.pages.append(Page(i + 1, lines, source))
    return doc


def load_text(doc_id: str, text: str) -> Document:
    """For pasted text or tests. Pages split on form-feed characters."""
    doc = Document(doc_id)
    for i, chunk in enumerate(text.split("\f")):
        doc.pages.append(Page(i + 1, _clean_lines(chunk)))
    return doc


def chunk_pages(doc: Document, max_chars: int = 14000) -> list[list[Page]]:
    """Group whole pages into chunks under max_chars, with one page of overlap so
    an action split across a page break is seen whole in at least one chunk."""
    chunks: list[list[Page]] = []
    current: list[Page] = []
    size = 0
    for page in doc.pages:
        page_size = len(page.numbered())
        if current and size + page_size > max_chars:
            chunks.append(current)
            current = [current[-1]]
            size = len(current[0].numbered())
        current.append(page)
        size += page_size
    if current:
        chunks.append(current)
    return chunks
