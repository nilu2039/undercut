"""Chunk the two 2026 guideline PDFs. Both are tagged doc_type='guideline': the FIA says
they have no regulatory value, but the stewards cite them.

- Driving Standards Guidelines (section 'DSG'): lettered sections "A. Overtaking on the
  INSIDE of a corner" ... "L. Yellow & Double Yellow Flags", plus a notes block and an
  appendix. One chunk per section, article = the letter ("DSG" + "A" etc. via section).
- Penalty Guidelines (section 'PG'): a 13-page landscape table. One chunk per offence,
  article = "PG.<n>" in document order, with the cited SR article and the sanction and
  penalty points per session. Parsed from pdfplumber words, not its table extraction:
  the ruling lines do not separate offences reliably, so offences are found from the
  vertical gaps between lines in the Offence column (11-13pt inside an offence, >= 15pt
  between offences), and every other word joins the offence nearest to it vertically
  (sanction cells are vertically centred and can start above the offence's first line).
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from undercut.parsing.pdf import Word, first_page, open_pdf, page_size, page_text, pages, plumber_pages
from undercut.regulations.extract import Line, layout_lines
from undercut.regulations.splitter import Chunk, paragraphs

# --- Driving Standards Guidelines ----------------------------------------------------------

DSG_HEADING = re.compile(
    r"^(?:(?P<letter>[A-L])\.\s*(?P<title>\S.*)|(?P<notes>IMPORTANT NOTES.*)|"
    r"(?P<appendix>APPENDIX\s+\d+)\s*:\s*(?P<atitle>.+))$"
)
HEADING_MAX_X = 60.0
DSG_FOOTER = re.compile(r"(\d{1,2}\s+[A-Z][a-z]+\s+20\d\d)\s*v\s*0*(\d+)")


@dataclass
class GuidelineDoc:
    path: Path
    section: str
    issue: int
    issue_date: date | None
    chunks: list[Chunk] = field(default_factory=list[Chunk])


def driving_standards(path: str | Path) -> GuidelineDoc:
    path = Path(path)
    with open_pdf(path) as doc:
        first = first_page(doc)
        width, height = page_size(first)
        footer = page_text(first, clip=(0, 775, width, height))
        m = DSG_FOOTER.search(" ".join(footer.split()))
        issue = int(m[2]) if m else 1
        issue_date = datetime.strptime(m[1], "%d %B %Y").date() if m else None
        lines = [ln for pno, page in enumerate(pages(doc), start=1) for ln in layout_lines(page, pno)]

    sections: list[tuple[str, str, list[Line]]] = [("PREAMBLE", "Preamble", [])]
    letters_seen: list[str] = []
    for ln in lines:
        m = DSG_HEADING.match(ln.text) if ln.x <= HEADING_MAX_X else None
        if m and m["letter"]:
            letters_seen.append(m["letter"])
            sections.append((m["letter"], m["title"].strip(), []))
        elif m and m["notes"]:
            covered = "-".join(letters_seen[:: max(1, len(letters_seen) - 1)]) if letters_seen else ""
            sections.append((f"NOTES {covered}".strip(), m["notes"].rstrip(": ").strip(), []))
        elif m and m["appendix"]:
            sections.append((m["appendix"].upper(), m["atitle"].strip(), []))
        else:
            sections[-1][2].append(ln)

    chunks = [
        Chunk(
            article=art,
            parent_article=None,
            title=title,
            text="\n".join(paragraphs(body)),
            part="Driving Standards Guidelines",
            kind="guideline",
            pages=sorted({ln.page for ln in body}),
        )
        for art, title, body in sections
        if body
    ]
    return GuidelineDoc(path, "DSG", issue, issue_date, chunks)


# --- Penalty Guidelines --------------------------------------------------------------------

# Column left edges in pt on the landscape page, read off the header row
# ("Offence | SR Article | Free Practice | PP | Qualifying | PP | TTCS | PP").
COLUMNS = (
    ("offence", 0),
    ("article", 292),
    ("fp", 365),
    ("fp_pp", 488),
    ("quali", 515),
    ("quali_pp", 640),
    ("race", 662),
    ("race_pp", 788),
)
TABLE_TOP_MIN = 50.0
FOOTER_TOP = 550.0
NEW_OFFENCE_GAP = 14.0  # pt between Offence-column lines
CATEGORY_CENTRE, CATEGORY_CENTRE_TOL = 425.0, 25.0  # category rows are centred across the sanctions
SESSION_LABELS = (("fp", "Free practice"), ("quali", "Qualifying"), ("race", "Race / TTCS"))


def _column(x0: float) -> str:
    return [name for name, left in COLUMNS if x0 >= left][-1]


@dataclass
class _Offence:
    page: int
    category: str | None
    top: float
    bottom: float
    cells: dict[str, list[tuple[float, float, str]]] = field(
        default_factory=dict[str, list[tuple[float, float, str]]]
    )

    def add(self, col: str, w: Word) -> None:
        self.cells.setdefault(col, []).append((round(w["top"]), w["x0"], w["text"]))

    def text(self, col: str) -> str:
        words = sorted(self.cells.get(col, []))
        lines = [" ".join(t for _, _, t in g) for _, g in itertools.groupby(words, key=lambda w: w[0])]
        return re.sub(r"\s+", " ", " ".join(lines)).strip()


def _page_offences(words: list[Word], pno: int, category: str | None) -> tuple[list[_Offence], str | None]:
    header = next((w["top"] for w in words if w["text"] == "Offence" and "Bold" in w["fontname"]), None)
    if header is None:
        return [], category
    words = [w for w in words if header + 8 < w["top"] < FOOTER_TOP]

    offences: list[_Offence] = []
    loose: list[Word] = []
    prev_offence_top: float | None = None
    last_category_top: float | None = None  # category headings can wrap onto two lines
    for top, grouped in itertools.groupby(
        sorted(words, key=lambda w: (round(w["top"]), w["x0"])), key=lambda w: round(w["top"])
    ):
        group = list(grouped)
        is_category = (
            all("Bold" in w["fontname"] for w in group)
            and abs((group[0]["x0"] + group[-1]["x1"]) / 2 - CATEGORY_CENTRE) <= CATEGORY_CENTRE_TOL
            and any(re.search(r"[A-Za-z]{3}", w["text"]) for w in group)
        )
        if is_category:
            label = " ".join(w["text"] for w in group)
            if label == "Sanctions":  # second line of the header row on page 1
                continue
            wraps = last_category_top is not None and top - last_category_top <= NEW_OFFENCE_GAP
            category = f"{category} {label}" if wraps and category else label
            last_category_top = top
            prev_offence_top = None  # the next offence line starts a new offence
            continue
        offence_words = [w for w in group if _column(w["x0"]) == "offence"]
        if offence_words:
            if prev_offence_top is None or top - prev_offence_top > NEW_OFFENCE_GAP or not offences:
                offences.append(_Offence(pno, category, top, top))
            offences[-1].bottom = top
            for w in offence_words:
                offences[-1].add("offence", w)
            prev_offence_top = top
        loose.extend(w for w in group if _column(w["x0"]) != "offence")

    for w in loose:  # join each sanction / article / PP word to the nearest offence
        if not offences:
            break

        def distance(o: _Offence, y: float = w["top"]) -> float:
            return 0.0 if o.top - 1 <= y <= o.bottom + 1 else min(abs(y - o.top), abs(y - o.bottom))

        min(offences, key=distance).add(_column(w["x0"]), w)
    return offences, category


def _offence_text(o: _Offence) -> str:
    lines = [f"Offence: {o.text('offence')}"]
    if art := o.text("article"):
        lines.append(f"Sporting Regulations article: {art}")
    for key, label in SESSION_LABELS:
        sanction, pp = o.text(key), o.text(f"{key}_pp")
        if sanction or pp:
            lines.append(f"{label}: {sanction or '-'}" + (f" (penalty points: {pp})" if pp else ""))
    return "\n".join(lines)


def penalty_guidelines(path: str | Path) -> GuidelineDoc:
    path = Path(path)
    chunks: list[Chunk] = []
    plumbed = plumber_pages(path)
    if plumbed:
        first = plumbed[0][0]
        m = re.search(r"VERSION:\s*0*(\d+)", first)
        issue = int(m[1]) if m else 1
        note = next((ln for ln in first.splitlines() if ln.startswith("IMPORTANT NOTE")), None)
        if note:
            chunks.append(Chunk("NOTE", None, "Important note", note, "Penalty Guidelines", "guideline", [1]))
        category: str | None = None
        parent_offence: str | None = None  # "- Causing a collision with ..." rows refine this
        n = 0
        for pno, (_, words) in enumerate(plumbed, start=1):
            offences, category = _page_offences(words, pno, category)
            for o in offences:
                n += 1
                name = o.text("offence")
                if name.startswith("- ") and parent_offence:
                    name_for_title = f"{parent_offence} › {name[2:]}"
                else:
                    parent_offence = re.split(r"\s+Note:", name)[0]
                    name_for_title = name
                chunks.append(
                    Chunk(
                        article=f"PG.{n}",
                        parent_article=None,
                        title=" › ".join(filter(None, [o.category, name_for_title[:160]])),
                        text=_offence_text(o),
                        part="Penalty Guidelines",
                        kind="guideline",
                        pages=[o.page],
                    )
                )
        return GuidelineDoc(path, "PG", issue, None, chunks)
    return GuidelineDoc(path, "PG", 1, None, chunks)
