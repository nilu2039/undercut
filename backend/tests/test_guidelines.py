"""Guideline parsers, run on the real 2026 PDFs (skipped when they are not on disk)."""

from pathlib import Path

import pytest

from undercut.config import get_settings
from undercut.regulations.guidelines import GuidelineDoc

GUIDES = get_settings().raw_dir / "guidelines"


def _need(name: str) -> Path:
    path = GUIDES / name
    if not path.exists():
        pytest.skip(f"{name} not on disk")
    return path


@pytest.fixture(scope="module")
def dsg() -> GuidelineDoc:
    from undercut.regulations.guidelines import driving_standards

    return driving_standards(_need("2026_f1_driving_standards_guidelines.pdf"))


@pytest.fixture(scope="module")
def pg() -> GuidelineDoc:
    from undercut.regulations.guidelines import penalty_guidelines

    return penalty_guidelines(_need("2026_f1_penalty_guidelines.pdf"))


def test_driving_standards_sections(dsg: GuidelineDoc):
    assert (dsg.section, dsg.issue, str(dsg.issue_date)) == ("DSG", 1, "2026-02-26")
    by = {c.article: c for c in dsg.chunks}
    assert list(by) == ["PREAMBLE", *"ABC", "NOTES A-C", *"DEFGHIJKL", "APPENDIX 1"]
    assert by["L"].title == "Yellow & Double Yellow Flags"
    assert "Article B1.8.4a & b will be strictly enforced" in by["L"].text
    assert all("ﬂ" not in c.text and "ﬁ" not in c.text for c in dsg.chunks)  # ligatures expanded


def test_penalty_guidelines_rows(pg: GuidelineDoc):
    by_title = {c.title: c for c in pg.chunks}
    speeding = by_title["Pit Lane Speed limits › Speeding in the pit lane during a race by less than 6km/h"]
    assert speeding.text.splitlines() == [
        "Offence: Speeding in the pit lane during a race by less than 6km/h",
        "Sporting Regulations article: B1.6.3(a)(iii)",
        "Race / TTCS: 5s Penalty (penalty points: 0)",
    ]
    collision = next(
        c for c in pg.chunks if (c.title or "").startswith("Driving Infringements › Causing a collision Note")
    )
    assert "Sporting Regulations article: App. L, Ch. IV, 2(d)" in collision.text
    assert "10s Penalty (Baseline)" in collision.text


def test_penalty_guidelines_sub_offences_and_categories(pg: GuidelineDoc):
    titles = [c.title for c in pg.chunks if c.title]
    assert (
        "Driving Infringements › Causing a collision › Causing a collision with apparent deliberate or reckless intent"
        in titles
    )
    categories = {t.split(" › ")[0] for t in titles if " › " in t}
    assert "Sanctions" not in categories  # header row, not a category
    assert "Stopping and Resuming a Race" in categories
    assert not any(c.endswith(")") for c in categories)  # bold sanction text is not a category
    assert len(pg.chunks) == 111
