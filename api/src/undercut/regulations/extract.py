"""Turn an FIA regulations PDF into a stream of classified lines, using pymupdf spans.

Why spans and not Markdown: the regulation PDFs encode meaning in layout and colour,
which Markdown loses (see docs/parser-choice.md):

- Page furniture (section title, date, issue, copyright, page number) sits in fixed bands
  at the top and bottom of every page, so it is dropped by position.
- Article IDs (`B1.3.1`) are bold spans at the left margin (x ~ 43pt). The contents pages
  list the same IDs in regular weight, so "bold at the margin" skips them.
- Colour carries status: pink = changed since the previous issue; red / orange / green =
  governance notes, document references, non-binding comments; white = hidden text.
- Deleted wording is pink with a strikethrough: a thin horizontal line drawn through the
  middle of the characters. Struck characters are removed from the text and kept in
  `Line.deleted`, so an article's text is its current wording only.
- Tables are found with `page.find_tables()` and emitted as one Markdown line each.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from undercut.parsing.pdf import (
    BBox,
    Document,
    Page,
    PdfSpan,
    Stroke,
    first_page,
    open_pdf,
    page_lines,
    page_size,
    page_strokes,
    page_tables,
    page_text,
    pages,
)

ARTICLE_ID = re.compile(r"^[A-F]\d+(?:\.\d+)+[a-z]?$")
# IDs can be split over spans in two colours ("C15.1" + ".1"), so match on the joined text.
ARTICLE_ID_PREFIX = re.compile(r"^([A-F]\d+(?:\.\d+)+[a-z]?)(?=\s|$)")
# "ARTICLE B1: ORGANISATION OF A COMPETITION" / "APPENDIX B1: DEFINITIONS"
PART_HEADING = re.compile(r"^(?P<kind>ARTICLE|APPENDIX)\s+(?P<id>[A-F]\d+)\s*:\s*(?P<title>.+)$", re.I)

PINK = {0xFF00FF, 0xFF40FF}
ANNOTATION = {0xC00000, 0xB02418, 0xFF9900, 0xFF9A00, 0x00B050}  # governance, references, comments
HIDDEN = {0xFFFFFF}

TOP_BAND = 40.0  # pt; header (section title, page label) sits above this
BOTTOM_BAND = 775.0  # pt on A4 (842pt); footer (copyright, date, issue, page number) below
ID_MAX_X = 60.0  # article IDs start at x ~ 43pt
SAME_LINE_TOL = 2.5  # pt; ID and its text are separate spans on the same baseline


@dataclass
class Line:
    page: int  # 1-based
    y: float
    x: float
    text: str
    kind: str = "body"  # body | annotation | table
    x1: float = 0.0  # right edge (titles stop short of the margin)
    article_id: str | None = None  # set when the line starts with a bold margin article ID
    part: tuple[str, str, str] | None = None  # (ARTICLE|APPENDIX, "B1", title)
    pink: str = ""  # pink (inserted or changed) text on this line, struck text excluded
    deleted: str = ""  # pink struck-through text: wording removed in this issue
    id_is_pink: bool = False
    id_is_struck: bool = False  # the article ID itself is struck through: article deleted

    @property
    def body(self) -> str:
        """Text without the leading article ID."""
        if self.article_id and not self.id_is_struck:
            return self.text[len(self.article_id) :].strip()
        return self.text


@dataclass
class _Span:
    x: float
    x1: float
    y: float
    text: str
    color: int
    bold: bool
    struck: bool = False


ITEM_MARKER = re.compile(r"^\(?([a-z]{1,4}|\d{1,2})[.)]\s")
COLUMN_GAP = 40.0  # pt; a gap this wide inside a row separates two columns of list items
RIGHT_COLUMN_X = 300.0
ITEM_X = (85.0, 100.0)  # first-level list items ("a.") start at x ~ 92pt


LIGATURES = str.maketrans({"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl"})


def _join(spans: list[_Span]) -> str:
    """Concatenate spans, adding a space where there is a visible gap between them.

    Colour and style changes split words into several spans ("Advi" "s" "ory"); those
    touch, so they must not get a space.
    """
    out = spans[0].text
    for prev, cur in zip(spans, spans[1:], strict=False):
        gap = cur.x - prev.x1 > 1.0
        if gap and not out.endswith(" ") and not cur.text.startswith((" ", ".")):
            out += " "
        out += cur.text
    return re.sub(r"\s+", " ", out.translate(LIGATURES)).strip()


def _split_columns(row: list[_Span]) -> list[list[_Span]]:
    """Split "a. Safety Delegate.    d. Sporting Delegate." into its two column cells."""
    for i in range(1, len(row)):
        if row[i].x - row[i - 1].x1 > COLUMN_GAP and ITEM_MARKER.match(_join(row[i:]) + " "):
            return [row[:i], row[i:]]
    return [row]


def _reorder_columns(lines: list[Line]) -> list[Line]:
    """Within a two-column list, read the left column top to bottom, then the right.

    A run is a maximal sequence of list-item lines (item markers at the item indent,
    their indented continuations, or right-column cells). Plain paragraph text
    ("And may nominate:") ends a run.
    """

    def in_run(ln: Line) -> bool:
        if ln.article_id or ln.part or ln.kind != "body":
            return False
        if ln.x >= RIGHT_COLUMN_X:
            return bool(ITEM_MARKER.match(ln.text + " "))
        if ITEM_X[0] <= ln.x <= ITEM_X[1]:
            return bool(ITEM_MARKER.match(ln.text + " "))
        return ln.x > ITEM_X[1]  # indented continuation

    out: list[Line] = []
    i = 0
    while i < len(lines):
        if not in_run(lines[i]):
            out.append(lines[i])
            i += 1
            continue
        j = i
        while j < len(lines) and in_run(lines[j]) and lines[j].page == lines[i].page:
            j += 1
        run = lines[i:j]
        if any(ln.x >= RIGHT_COLUMN_X for ln in run):
            run = [ln for ln in run if ln.x < RIGHT_COLUMN_X] + [ln for ln in run if ln.x >= RIGHT_COLUMN_X]
        out.extend(run)
        i = j
    return out


@dataclass
class IssueInfo:
    issue: int | None
    issue_date: date | None


@dataclass
class ExtractedDoc:
    path: Path
    section: str
    info: IssueInfo
    lines: list[Line] = field(default_factory=list[Line])


def _inside(x: float, y: float, bbox: BBox) -> bool:
    x0, y0, x1, y1 = bbox
    return x0 - 1 <= x <= x1 + 1 and y0 - 1 <= y <= y1 + 1


def _is_struck_any(bbox: BBox, marks: list[Stroke]) -> bool:
    """Does any stroke cross this span's box at all? (cheap pre-check before per-char work)"""
    x0, y0, x1, y1 = bbox
    return any(a < x1 and b > x0 and y0 < y < y1 for a, b, y in marks)


def _strike_marks(page: Page) -> list[Stroke]:
    """Thin horizontal strokes in the body band: strikethrough candidates."""
    return [s for s in page_strokes(page) if TOP_BAND < s.y < BOTTOM_BAND]


def is_struck(bbox: BBox, marks: list[Stroke]) -> bool:
    """A stroke through the middle of the glyph box (underlines sit lower, near the baseline)."""
    x0, y0, x1, y1 = bbox
    cx, h = (x0 + x1) / 2, y1 - y0
    return any(a <= cx <= b and y0 + 0.35 * h < y < y1 - 0.2 * h for a, b, y in marks)


def _split_struck(span: PdfSpan, y: float, marks: list[Stroke]) -> list[_Span]:
    """Split a rawdict span into runs of struck / not-struck characters."""
    pieces: list[_Span] = []
    bold = bool(span["flags"] & 16)
    for ch in span.get("chars", []):
        struck = is_struck(ch["bbox"], marks)
        if pieces and pieces[-1].struck == struck:
            pieces[-1].text += ch["c"]
            pieces[-1].x1 = ch["bbox"][2]
        else:
            pieces.append(_Span(ch["bbox"][0], ch["bbox"][2], y, ch["c"], span["color"], bold, struck))
    return [p for p in pieces if p.text.strip()]


def layout_lines(page: Page, pno: int) -> list[Line]:
    """One page as classified, reading-order lines (see the module docstring)."""
    tables = page_tables(page)

    # Character boxes are only needed where a pink span may be struck through, and
    # "rawdict" is slower, so use it only on pages that have strike candidates.
    marks = _strike_marks(page)
    spans: list[_Span] = []
    for line in page_lines(page, raw=bool(marks)):
        y = line["bbox"][1]
        if y < TOP_BAND or y > BOTTOM_BAND:
            continue
        for s in line["spans"]:
            text = "".join(c["c"] for c in s.get("chars", [])) if marks else s.get("text", "")
            if not text.strip() or s["color"] in HIDDEN:
                continue
            x = s["bbox"][0]
            if any(_inside(x, y, t.bbox) for t in tables):
                continue
            if marks and s["color"] in PINK and _is_struck_any(s["bbox"], marks):
                spans.extend(_split_struck(s, y, marks))
            else:
                spans.append(_Span(x, s["bbox"][2], y, text, s["color"], bool(s["flags"] & 16)))

    # Group spans into visual lines by baseline, then read left to right.
    spans.sort(key=lambda s: (s.y, s.x))
    grouped: list[list[_Span]] = []
    for s in spans:
        if grouped and abs(grouped[-1][0].y - s.y) <= SAME_LINE_TOL:
            grouped[-1].append(s)
        else:
            grouped.append([s])
    rows: list[list[_Span]] = []
    for row in grouped:
        row.sort(key=lambda s: s.x)
        rows.extend(_split_columns(row))

    out: list[Line] = []
    for full_row in rows:
        row = [s for s in full_row if not s.struck]
        struck = [s for s in full_row if s.struck]
        text = _join(row) if row else ""
        if not text and not struck:
            continue
        first = row[0] if row else full_row[0]
        is_annotation = bool(row) and all(s.color in ANNOTATION for s in row)
        pink = [s for s in row if s.color in PINK]
        line = Line(
            page=pno,
            y=first.y,
            x=first.x,
            text=text,
            x1=max(sp.x1 for sp in full_row),
            kind="annotation" if is_annotation else "body",
            pink=_join(pink) if pink else "",
            deleted=_join(struck) if struck else "",
        )
        if not row and struck[0].bold and struck[0].x <= ID_MAX_X:
            if m := ARTICLE_ID_PREFIX.match(line.deleted):
                line.article_id, line.id_is_struck = m[1], True  # a deleted article starts here
        elif row and first.bold and first.x <= ID_MAX_X:
            if m := ARTICLE_ID_PREFIX.match(text):
                line.article_id = m[1]
                line.id_is_pink = first.color in PINK
            elif m := PART_HEADING.match(text):
                line.part = (m["kind"].upper(), m["id"], m["title"].strip())
        out.append(line)

    for t in tables:
        if md := t.markdown.strip():
            out.append(Line(page=pno, y=t.bbox[1], x=t.bbox[0], text=md, kind="table"))
    out.sort(key=lambda ln: (ln.y, ln.x))
    return _reorder_columns(out)


_ISSUE_RE = re.compile(r"Issue\s+0*(\d+)", re.I)
_DATE_RE = re.compile(r"\b(\d{1,2}\s+[A-Z][a-z]+\s+20\d\d)\b")
_FILENAME_RE = re.compile(r"Section (?P<section>[A-F]).*?Iss (?P<issue>\d+) - (?P<date>\d{4}-\d{2}-\d{2})")


def issue_info(doc: Document, path: Path) -> IssueInfo:
    """Issue number and date from the first page's footer, falling back to the filename."""
    first = first_page(doc)
    width, height = page_size(first)
    footer = page_text(first, clip=(0, BOTTOM_BAND, width, height))
    issue = int(m[1]) if (m := _ISSUE_RE.search(footer)) else None
    issue_date: date | None = None
    if m := _DATE_RE.search(footer):
        try:
            issue_date = datetime.strptime(m[1], "%d %B %Y").date()
        except ValueError:
            pass
    if (issue is None or issue_date is None) and (fm := _FILENAME_RE.search(path.name)):
        issue = issue or int(fm["issue"])
        issue_date = issue_date or date.fromisoformat(fm["date"])
    return IssueInfo(issue, issue_date)


def section_of(path: Path) -> str:
    if m := re.search(r"Section ([A-F])\b", path.name):
        return m[1]
    raise ValueError(f"cannot tell the section from {path.name!r}")


def extract(path: str | Path) -> ExtractedDoc:
    path = Path(path)
    with open_pdf(path) as doc:
        lines = [ln for pno, page in enumerate(pages(doc), start=1) for ln in layout_lines(page, pno)]
        return ExtractedDoc(path=path, section=section_of(path), info=issue_info(doc, path), lines=lines)
