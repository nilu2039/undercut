"""Read a stewards' document's header and body fields from its plain text. Hand-written.

Page 1 is a list of label lines, each followed by its value on the next line(s):

    From / The Stewards / To / The Team Manager, / Oracle Red Bull Racing /
    Document / 64 / Date / 21 November 2026 / Time / 23:57 / [Title / ...]

Decisions then carry a body block with the same layout: No / Driver, Competitor, Time,
Session, Fact, Infringement (value on the same line), Decision, Reason.

"From: The Stewards" alone does not identify a decision: classifications, grids, the
entry list and the timetable are also from the stewards. See `is_decision`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time

HEADER_LABELS = ("From", "To", "Document", "Date", "Time", "Title")
BODY_LABELS = ("No / Driver", "Competitor", "Time", "Session", "Fact", "Infringement", "Decision", "Reason")
LABEL_ALIASES = {"Reasons": "Reason"}
# Appeal boilerplate and the stewards' names close the last section, whichever it is.
SECTION_END = re.compile(r"^(Note|Competitors are reminded|Decisions of the Stewards are taken)\b")
# FIA titles have typos and stray brackets: "Infringment - Car 14 - ...", "(Infringement - ...".
DECISION_TITLE = re.compile(r"^\W*(Infr\w*|Decision|Offence)\b", re.I)
# "No / Driver" value: "6 - Isack Hadjar" (FIA sometimes writes "06").
DRIVER = re.compile(r"^(\d+)\s*[-–]\s*(.+)$")


def normalise(text: str) -> list[str]:
    """Plain-text lines with non-breaking spaces made ordinary and blank lines dropped."""
    return [ln for ln in (" ".join(raw.replace("\xa0", " ").split()) for raw in text.splitlines()) if ln]


@dataclass
class Header:
    sender: str  # "From"
    to: list[str]  # teams / recipients
    doc_number: int | None
    date: date | None
    time: time | None
    title: str | None


@dataclass
class Body:
    car_number: int | None
    driver: str | None
    team: str | None  # "Competitor"
    session: str | None
    fact: str | None
    infringement: str | None
    decision: str | None
    reason: str | None


def _value(lines: list[str], i: int, stop: tuple[str, ...]) -> tuple[list[str], int]:
    """Value lines after the label at index i, up to the next label in `stop`."""
    out: list[str] = []
    j = i + 1
    while j < len(lines) and lines[j] not in stop:
        out.append(lines[j])
        j += 1
    return out, j


def parse_header(text: str) -> Header | None:
    lines = normalise(text)
    if "From" not in lines:
        return None
    i = lines.index("From")
    fields: dict[str, list[str]] = {}
    while i < len(lines) and lines[i] in HEADER_LABELS and lines[i] not in fields:
        label = lines[i]
        value, j = _value(lines, i, HEADER_LABELS)
        if label != "To":  # single-line fields: what follows the first line is body text
            value, j = value[:1], i + 2
        fields[label] = value
        i = j
    first = {k: v[0] for k, v in fields.items() if v}
    to_lines = fields.get("To", [])
    if to_lines and to_lines[0].lower().startswith("the team manager"):
        to = [" ".join(to_lines[1:])] if len(to_lines) > 1 else []
    else:
        to = [t.strip() for t in ", ".join(to_lines).split(",") if t.strip()]
    doc = first.get("Document", "")
    return Header(
        sender=first.get("From", ""),
        to=to,
        doc_number=int(doc) if doc.isdigit() else None,
        date=_date(first.get("Date")),
        time=_time(first.get("Time")),
        title=first.get("Title"),
    )


def _date(value: str | None) -> date | None:
    try:
        return datetime.strptime(value, "%d %B %Y").date() if value else None
    except ValueError:
        return None


def _time(value: str | None) -> time | None:
    try:
        return datetime.strptime(value, "%H:%M").time() if value else None
    except ValueError:
        return None


def parse_body(text: str) -> Body:
    lines = normalise(text)
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for raw in lines:
        ln = LABEL_ALIASES.get(raw, raw)
        if ln in BODY_LABELS and ln not in sections:
            current = ln
            sections[current] = []
        elif ln.startswith("Infringement ") and "Infringement" not in sections:
            current = "Infringement"
            sections[current] = [ln.removeprefix("Infringement ")]
        elif current and SECTION_END.match(ln):
            current = None
        elif current:
            sections[current].append(ln)

    def get(label: str) -> str | None:
        return " ".join(sections[label]) or None if label in sections else None

    driver = DRIVER.match(get("No / Driver") or "")
    return Body(
        car_number=int(driver[1]) if driver else None,
        driver=driver[2] if driver else None,
        # without a driver, "Competitor" heads a multi-driver table (deleted lap times), not one team;
        # first line only: a body "Time" label after it can be missed when the header also has "Time"
        team=sections["Competitor"][0] if driver and sections.get("Competitor") else None,
        session=get("Session"),
        fact=get("Fact"),
        infringement=get("Infringement"),
        decision=get("Decision"),
        reason="\n".join(sections.get("Reason", [])) or None,
    )


def is_decision(header: Header | None, body: Body, title: str) -> bool:
    """A stewards' decision: from the stewards, and either a Decision field or a decision title.

    The title test keeps documents whose decision is an enclosed table ("Infringement - Free
    Practice 2 Deleted Lap Times") or a short notice ("Decision - Car 87 - Permission to
    start"). Summonses, classifications, grids and timetables pass neither test.
    """
    if header is None or header.sender != "The Stewards":
        return False
    return body.decision is not None or bool(DECISION_TITLE.match(title))


# "B 5.13.2", "B1.6.3(a)(i)", "B1.6.2a", "B8.2.2b" -> "B5.13.2", "B1.6.3a", "B1.6.2a", "B8.2.2b".
# Roman sub-items are dropped: regulation chunks go down to lettered items.
CITATION = re.compile(r"\b([A-F])\s?(\d+(?:\.\d+)+)(?:\s?\(?([a-z])\)?(?![a-z]))?")


# International Sporting Code, Appendix L (driving conduct): decisions write
# "Appendix L, Chapter IV, Article 2 d)", the Penalty Guidelines "App. L, Ch. IV, 2(d)".
ISC_CITATION = re.compile(
    r"App(?:endix|\.)\s*L,?\s*(?:Chapter|Ch\.)\s*([IVX]+),?\s*(?:(?:Articles?|Art\.?)\s*)?(\d+)\s?\(?([a-z])?\)?"
)


# Appendix H (flag signals): "Appendix H, Article 2.5.5 b)" / Penalty Guidelines "App. H, 2.5.5(e)".
ISC_APP_H_CITATION = re.compile(r"App(?:endix|\.)\s*H,?\s*(?:Article\s*)?(\d+(?:\.\d+)+)\s?\(?([a-z])?\)?")
# Main-Code articles: "Article 12.4.1.e of the FIA International Sporting Code" ("FIA" optional).
ISC_CODE_CITATION = re.compile(
    r"Article\s+(\d+(?:\.\d+)+)\.?([a-z])?\s+of the (?:FIA )?International Sporting Code"
)


def citations(text: str) -> list[str]:
    """Articles cited in the text, in order, unique.

    F1 regulations are normalised to the chunk IDs ("B5.13.2"); ISC references to
    "ISC App L Ch IV 2d", "ISC App H 2.5.5b" and "ISC 12.2.1i", the same forms for decisions
    and the Penalty Guidelines.
    """
    found = [f"{sec}{num}{letter or ''}" for sec, num, letter in CITATION.findall(text)]
    found += [f"ISC App L Ch {ch} {art}{letter}" for ch, art, letter in ISC_CITATION.findall(text)]
    found += [f"ISC App H {num}{letter}" for num, letter in ISC_APP_H_CITATION.findall(text)]
    found += [f"ISC {num}{letter}" for num, letter in ISC_CODE_CITATION.findall(text)]
    return list(dict.fromkeys(found))
