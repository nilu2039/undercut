"""Typed boundary around the PDF libraries. Nothing else imports pymupdf or pdfplumber.

pymupdf, pdfplumber and pymupdf4llm ship incomplete type information: `get_text()` returns
`str | list | dict` depending on its argument, drawings and words are plain dicts, and many
attributes are untyped. Under strict type checking every value read from them is "Unknown",
and that spreads into all code using it. So this module reads the libraries through `Any`
and hands back our own typed structures; callers only ever see known types.

Every FIA PDF here is text-based, so OCR stays off. pymupdf4llm >= 2.x defaults to
use_ocr=True and OCRs any page it thinks has image text (e.g. the FIA logo), which is slow
and can inject garbage — always go through `to_markdown` below.
"""

from __future__ import annotations

from collections.abc import Generator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple, NotRequired, TypedDict, cast

import pdfplumber
import pymupdf
import pymupdf4llm

BBox = tuple[float, float, float, float]  # x0, y0, x1, y1
type Document = pymupdf.Document  # re-exported for annotations elsewhere
type Page = pymupdf.Page


class PdfChar(TypedDict):
    c: str
    bbox: BBox


class PdfSpan(TypedDict):
    bbox: BBox
    color: int
    flags: int  # bit 4 (16) = bold
    text: NotRequired[str]  # "dict" mode
    chars: NotRequired[list[PdfChar]]  # "rawdict" mode


class PdfLine(TypedDict):
    bbox: BBox
    spans: list[PdfSpan]


class Stroke(NamedTuple):
    """A thin horizontal line or rectangle drawn on the page (strikethrough candidate)."""

    x0: float
    x1: float
    y: float


@dataclass(frozen=True)
class TableBox:
    bbox: BBox
    markdown: str


class Word(TypedDict):
    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    fontname: str


# --- pymupdf -------------------------------------------------------------------------------


@contextmanager
def open_pdf(path: str | Path) -> Generator[pymupdf.Document]:
    doc = pymupdf.open(path)
    try:
        yield doc
    finally:
        doc.close()


def pages(doc: pymupdf.Document) -> Iterator[pymupdf.Page]:
    d: Any = doc
    for i in range(int(d.page_count)):
        yield d.load_page(i)


def first_page(doc: pymupdf.Document) -> pymupdf.Page:
    return next(pages(doc))


def page_size(page: pymupdf.Page) -> tuple[float, float]:
    rect: Any = cast(Any, page).rect
    return float(rect.width), float(rect.height)


def page_text(page: pymupdf.Page, clip: BBox | None = None) -> str:
    p: Any = page
    return str(p.get_text("text", clip=pymupdf.Rect(*clip) if clip else None))


def page_lines(page: pymupdf.Page, raw: bool = False) -> list[PdfLine]:
    """All text lines of the page. raw=True adds per-character boxes (slower)."""
    p: Any = page
    blocks: list[dict[str, Any]] = p.get_text("rawdict" if raw else "dict")["blocks"]
    return [cast(PdfLine, line) for block in blocks for line in block.get("lines", [])]


def page_strokes(page: pymupdf.Page) -> list[Stroke]:
    """Thin horizontal lines (< 0.6pt tall) and rectangles (< 1.6pt tall) wider than 2pt."""
    p: Any = page
    strokes: list[Stroke] = []
    for drawing in p.get_drawings():
        for item in drawing["items"]:
            kind = item[0]
            if kind == "l":
                a, b = item[1], item[2]
                if abs(a.y - b.y) < 0.6 and abs(b.x - a.x) > 2:
                    strokes.append(Stroke(float(min(a.x, b.x)), float(max(a.x, b.x)), float(a.y)))
            elif kind == "re":
                r = item[1]
                if r.height < 1.6 and r.width > 2:
                    strokes.append(Stroke(float(r.x0), float(r.x1), float((r.y0 + r.y1) / 2)))
    return strokes


def page_tables(page: pymupdf.Page) -> list[TableBox]:
    p: Any = page
    finder: Any = p.find_tables()
    if finder is None:
        return []
    tables: list[TableBox] = []
    for t in finder.tables:
        x0, y0, x1, y1 = (float(v) for v in t.bbox)
        tables.append(TableBox((x0, y0, x1, y1), str(t.to_markdown())))
    return tables


def to_markdown(path: str | Path) -> str:
    """pymupdf4llm Markdown with OCR forced off (used for stewards' decisions)."""
    lib: Any = pymupdf4llm  # untyped library: read it through Any
    md: Any = lib.to_markdown(str(path), use_ocr=False)
    return str(md)


def first_page_text(path: str | Path) -> str:
    """Plain text of page 1, for header fields (label line, then value line)."""
    with open_pdf(path) as doc:
        return page_text(first_page(doc))


# --- pdfplumber ----------------------------------------------------------------------------


def plumber_pages(path: str | Path) -> list[tuple[str, list[Word]]]:
    """(plain text, words with positions and font name) for every page."""
    out: list[tuple[str, list[Word]]] = []
    pdf: Any = pdfplumber.open(path)
    try:
        for page in pdf.pages:
            raw: list[dict[str, Any]] = page.extract_words(extra_attrs=["fontname"])
            words = [
                Word(
                    text=str(w["text"]),
                    x0=float(w["x0"]),
                    x1=float(w["x1"]),
                    top=float(w["top"]),
                    bottom=float(w["bottom"]),
                    fontname=str(w["fontname"]),
                )
                for w in raw
            ]
            out.append((str(page.extract_text() or ""), words))
    finally:
        pdf.close()
    return out
