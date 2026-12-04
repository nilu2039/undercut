"""Article splitter tests.

Unit tests build `Line`s by hand, copying the layout of real articles in the 2026
Sporting Regulations (Section B, Issue 09): IDs at x=42.6pt, body at x=92.2pt, list
items "a." at x=92.2pt with their continuation lines at x=113.4pt, 15.5pt line spacing.

Integration tests at the bottom run the real PDFs and skip when they are not on disk
(data/raw is gitignored).
"""

import glob
from typing import Any

import pytest

from undercut.config import get_settings
from undercut.regulations.extract import Line
from undercut.regulations.splitter import Chunk, own_title, parent_of, split

ID_X, BODY_X, CONT_X, RIGHT_X = 42.6, 92.2, 113.4, 365.0


class Page:
    """Lays out lines top to bottom like a regulations page."""

    def __init__(self, page: int = 4, y: float = 70.0) -> None:
        self.page, self.y = page, y
        self.lines: list[Line] = []

    def add(self, text: str, x: float = BODY_X, gap: float = 15.5, **kw: Any) -> "Page":
        self.y += gap
        x1: float = kw.pop("x1", 550.0)
        self.lines.append(Line(page=self.page, y=self.y, x=x, x1=x1, text=text, **kw))
        return self

    def part(self, kind: str, pid: str, title: str) -> "Page":
        return self.add(f"{kind} {pid}: {title}", x=ID_X, gap=21.5, part=(kind, pid, title))

    def article(self, aid: str, body: str = "", x1: float = 550.0, **kw: Any) -> "Page":
        return self.add(f"{aid} {body}".strip(), x=ID_X, gap=21.5, article_id=aid, x1=x1, **kw)


def by_id(chunks: list[Chunk]) -> dict[str, Chunk]:
    """Live chunks by article ID (deleted articles can share an ID with their replacement)."""
    return {c.article: c for c in chunks if c.kind != "removed"}


# --- parent_of ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "article, parent",
    [
        ("B1.6.3a", "B1.6.3"),  # lettered item / sub-article
        ("C7.4.1b", "C7.4.1"),  # lettered item of C7.4.1
        ("B1.6.3", "B1.6"),
        ("D1.2.3.4", "D1.2.3"),  # four-level numbering in Section D
        ("B5.13", None),  # top-level article: its parent is the "ARTICLE B5" part
        ("B11.8", None),
    ],
)
def test_parent_of(article: str, parent: str | None):
    assert parent_of(article) == parent


# --- titles -------------------------------------------------------------------------------


def test_own_title_detects_short_heading():
    p = Page().article("B1.3", "Officials", x1=140).article("B1.3.1", "From among holders of ...")
    assert own_title(p.lines[0], p.lines[1]) == "Officials"


def test_own_title_rejects_wrapped_prose():
    # B5.13.7: first line runs to the right margin and continues in lower case.
    p = (
        Page()
        .article("B5.13.7", "Each lap completed while the Safety Car is deployed will be counted as a")
        .add("lap of the TTCS. However, if the procedure set out in Article B5.10 is followed,")
    )
    assert own_title(p.lines[0], p.lines[1]) is None


def test_own_title_allows_quoted_term_after_heading():
    # C2.4 "Reference Volumes and Surfaces" followed by a definition starting with a quote.
    p = Page().article("C2.4", "Reference Volumes and Surfaces", x1=250).add("“Reference Volumes” and ...")
    assert own_title(p.lines[0], p.lines[1]) == "Reference Volumes and Surfaces"


# --- splitting ----------------------------------------------------------------------------


def b1_3() -> Page:
    """B1.3 Officials / B1.3.1 with items a-c / B1.3.2 with items a-b."""
    return (
        Page()
        .part("ARTICLE", "B1", "ORGANISATION OF A COMPETITION")
        .add("Advisory Committee: SAC", x=48.7, kind="annotation")
        .article("B1.3", "Officials", x1=140)
        .article(
            "B1.3.1", "From among holders of an FIA Super Licence the following officials will be nominated by"
        )
        .add("the FIA:")
        .add("a. A minimum of three and a maximum of four stewards, one of whom will be appointed")
        .add("chair.", x=CONT_X)
        .add("b. A Race Director.")
        .add("c. A Permanent Starter.")
        .article("B1.3.2", "From among holders of an FIA Super Licence the following officials will be")
        .add("nominated by the ASN:")
        .add("a. One steward from among the ASNs nationals.")
        .add("b. The clerk of the course.")
    )


def test_title_only_heading_is_not_a_chunk_but_titles_its_children():
    chunks = by_id(split(b1_3().lines))
    assert "B1.3" not in chunks
    assert chunks["B1.3.1"].title == "Officials"
    assert chunks["B1.3.1"].parent_article == "B1.3"
    assert chunks["B1.3.1"].part == "ARTICLE B1: ORGANISATION OF A COMPETITION"


def test_paragraph_keeps_items_and_rejoins_wrapped_lines():
    text = by_id(split(b1_3().lines))["B1.3.1"].text
    assert text.splitlines() == [
        "From among holders of an FIA Super Licence the following officials will be nominated by the FIA:",
        "a. A minimum of three and a maximum of four stewards, one of whom will be appointed chair.",
        "b. A Race Director.",
        "c. A Permanent Starter.",
    ]


def test_lettered_items_become_sub_article_chunks():
    chunks = by_id(split(b1_3().lines))
    assert [a for a in chunks if a.startswith("B1.3.1")] == ["B1.3.1", "B1.3.1a", "B1.3.1b", "B1.3.1c"]
    item = chunks["B1.3.1a"]
    assert item.kind == "item"
    assert item.parent_article == "B1.3.1"
    assert (
        item.text
        == "a. A minimum of three and a maximum of four stewards, one of whom will be appointed chair."
    )


def test_annotations_are_dropped():
    assert all("Advisory Committee" not in c.text for c in split(b1_3().lines))


def test_roman_sub_items_stay_inside_their_letter():
    # B1.6.3: "a. A speed limit of 80km/h ..." with i. / ii. below it.
    p = (
        Page()
        .part("ARTICLE", "B1", "ORGANISATION OF A COMPETITION")
        .article("B1.6.3", "Driving in the Pit Entry Road, Pit Lane And Pit Exit Road", x1=420)
        .add("a. A speed limit of 80km/h will be imposed in the Pit Lane during the whole Competition.")
        .add("i. Any Competitor whose driver exceeds the limit during any free practice session", x=CONT_X)
        .add("will be fined €100 for each km/h above the limit, up to a maximum of €1000.", x=134.6)
        .add("ii. In accordance with Article B1.9.3 the stewards may impose an additional penalty", x=CONT_X)
        .add("b. During the Race, drivers may only use the Pit Lane when they are entering it.")
    )
    chunks = by_id(split(p.lines))
    assert chunks["B1.6.3"].title == "Driving in the Pit Entry Road, Pit Lane And Pit Exit Road"
    assert chunks["B1.6.3a"].text.splitlines() == [
        "a. A speed limit of 80km/h will be imposed in the Pit Lane during the whole Competition.",
        "i. Any Competitor whose driver exceeds the limit during any free practice session "
        "will be fined €100 for each km/h above the limit, up to a maximum of €1000.",
        "ii. In accordance with Article B1.9.3 the stewards may impose an additional penalty",
    ]
    assert chunks["B1.6.3b"].text.startswith("b. During the Race")


def test_text_between_two_lists_is_its_own_paragraph():
    # B1.2.1: "... e. Media Delegate." then "And may nominate:" then "f. ..." at item level.
    p = (
        Page()
        .part("ARTICLE", "B1", "ORGANISATION OF A COMPETITION")
        .article("B1.2.1", "For each Competition the FIA will nominate the following delegates:")
        .add("a. Safety Delegate.")
        .add("b. Medical Delegate.")
        .add("And may nominate:")
        .add("c. A Deputy Race Director.")
    )
    chunks = by_id(split(p.lines))
    assert chunks["B1.2.1"].text.splitlines()[2:4] == ["b. Medical Delegate.", "And may nominate:"]
    assert chunks["B1.2.1b"].text == "b. Medical Delegate."
    assert chunks["B1.2.1c"].text == "c. A Deputy Race Director."


def test_sentence_starting_with_a_letter_is_not_a_list():
    # A list must start at "a." and run in order.
    p = (
        Page()
        .part("ARTICLE", "B1", "X")
        .article("B1.9.1", "The stewards may impose penalties.")
        .add("c. This is a stray line that only looks like an item.")
    )
    assert [c.article for c in split(p.lines)] == ["B1.9.1"]


def test_number_used_twice_is_kept_with_a_suffix():
    # Defensive: if a live article number were ever printed twice, keep both.
    p = (
        Page(page=8)
        .part("ARTICLE", "B1", "X")
        .article("B1.5.11", "Rain Hazard", x1=150)
        .add("If the Official Weather Service predicts that the probability of precipitation ...")
        .article("B1.5.11", "Normal & Low Grip Condition(s)", x1=250)
        .add("a. The Race Director may at any time declare “Low Grip Conditions”.")
    )
    chunks = by_id(split(p.lines))
    assert chunks["B1.5.11"].title == "Rain Hazard"
    assert chunks["B1.5.11-2"].title == "Normal & Low Grip Condition(s)"
    assert chunks["B1.5.11-2"].parent_article == "B1.5"
    assert chunks["B1.5.11-2a"].parent_article == "B1.5.11-2"


def test_real_suffixed_article_wins_over_item_with_same_id():
    # Defensive: no 2026 PDF prints a letter-suffixed article heading, but if one ever
    # did (C7.4.1b next to item "b." of C7.4.1), the article must win.
    p = (
        Page()
        .part("ARTICLE", "C7", "OIL AND COOLANT SYSTEMS")
        .article("C7.4.1", "The heat exchanger core:")
        .add("a. must be made from aluminium alloy.")
        .add("b. must be of a tube and fin design.")
        .article("C7.4.1b", "The Heat Exchanger Core must not be produced using additive manufacturing.")
    )
    chunks = by_id(split(p.lines))
    assert chunks["C7.4.1b"].kind == "article"
    assert chunks["C7.4.1a"].kind == "item"


def test_contents_pages_and_future_year_appendix_are_skipped():
    p = (
        Page(page=1)
        .part("ARTICLE", "B1", "ORGANISATION OF A COMPETITION 4")  # contents entry
        .part("ARTICLE", "B9", "PERSONNEL LIMITATIONS 70")  # contents entry
    )
    body = (
        Page(page=4)
        .part("ARTICLE", "B1", "ORGANISATION OF A COMPETITION")
        .article("B1.1.1", "A Competition commences four (4) hours before FP1 is scheduled to start.")
        .part("APPENDIX", "B1", "DEFINITIONS")
        .add("“Competition” means ...", x=ID_X)
        .add("“Track” means ...", x=ID_X, gap=21.5)
        .part("APPENDIX", "B5", "APPROVED CHANGES TO SECTION B FOR SUBSEQUENT YEARS")
        .article("B2.1.1", "2027 wording that must not be ingested.")
    )
    chunks = split(p.lines + body.lines)
    assert [c.article for c in chunks] == ["B1.1.1", "APPENDIX B1"]
    assert chunks[0].part == "ARTICLE B1: ORGANISATION OF A COMPETITION"
    assert chunks[1].text.splitlines() == ["“Competition” means ...", "“Track” means ..."]


def test_pink_text_is_collected():
    p = (
        Page()
        .part("ARTICLE", "B5", "X")
        .article("B5.13.2", "During a SC Deployment", x1=230)
        .add("At any time whilst the Safety Car is deployed:", pink="whilst the Safety Car is deployed")
    )
    assert by_id(split(p.lines))["B5.13.2"].pink == "whilst the Safety Car is deployed"


# --- integration: real PDFs ---------------------------------------------------------------


def _pdf(section: str) -> str:
    found = glob.glob(str(get_settings().raw_dir / "regulations" / "2026" / f"*Section {section} *.pdf"))
    if not found:
        pytest.skip("regulation PDFs not on disk")
    return found[0]


@pytest.fixture(scope="module")
def section_b() -> dict[str, Chunk]:
    from undercut.regulations.extract import extract

    return by_id(split(extract(_pdf("B")).lines))


@pytest.mark.parametrize(
    "article, title, starts",
    [
        (
            "B1.6.3a",
            "Pit Entry Road, Pit Lane And Pit Exit Road › Driving in the Pit Entry Road, Pit Lane And "
            "Pit Exit Road",
            "a. A speed limit of 80km/h",
        ),
        ("B1.8.4a", "Driving", "a. Single Waved Yellow Flag"),
        ("B5.13.2", "Safety Car (SC) › During a SC Deployment", "At any time whilst the Safety Car"),
        ("B1.2.1k", "FIA Delegates", "k. A Medical Car Driver."),  # right column of a 2-column list
    ],
)
def test_real_section_b_articles(section_b: dict[str, Chunk], article: str, title: str, starts: str):
    c = section_b[article]
    assert c.title == title
    assert c.text.startswith(starts)


def test_real_section_b_has_no_future_year_or_contents_chunks(section_b: dict[str, Chunk]):
    assert all("SUBSEQUENT YEARS" not in c.part for c in section_b.values())
    assert section_b["B1.5.11"].title == "General Safety › Normal & Low Grip Condition(s)"
    assert "B1.5.11-2" not in section_b  # the old B1.5.11 was deleted, not duplicated


def test_real_section_c_split_span_ids():
    # Section C prints "C15.1" and ".1" as two spans in different colours.
    from undercut.regulations.extract import extract

    chunks = by_id(split(extract(_pdf("C")).lines))
    assert {"C15.1.1", "C15.1.2", "C15.1.3"} <= chunks.keys()
    # C7.4.1b is item "b." of C7.4.1 (it only looks like an article ID in a reference table).
    assert chunks["C7.4.1b"].kind == "item"
    assert chunks["C7.4.1b"].text.startswith("b. The Heat Exchanger Core must not be produced")


def test_struck_text_is_removed_from_article_text():
    p = (
        Page()
        .part("ARTICLE", "B1", "X")
        .article("B1.6.2", "No driver may drive in the Pit Lane in a manner that creates an unsafe")
        .add("situation for others.", deleted="in any way that could endanger")
    )
    c = by_id(split(p.lines))["B1.6.2"]
    assert "endanger" not in c.text
    assert c.deleted == "in any way that could endanger"


def test_deleted_article_replaced_under_same_number():
    # Section B Issue 09 strikes out B1.5.11 "Rain Hazard" and inserts a new B1.5.11
    # "Normal & Low Grip Condition(s)" with a pink ID.
    p = (
        Page(page=8)
        .part("ARTICLE", "B1", "X")
        .add("", x=ID_X, gap=21.5, deleted="B1.5.11 Rain Hazard", article_id="B1.5.11", id_is_struck=True)
        .add("", deleted="If the Official Weather Service predicts ...")
        .article("B1.5.11", "Normal & Low Grip Condition(s)", x1=250, id_is_pink=True)
        .add("a. The Race Director may at any time declare “Low Grip Conditions”.")
    )
    chunks = split(p.lines)
    live = [c for c in chunks if c.article == "B1.5.11" and c.kind == "article"]
    gone = [c for c in chunks if c.kind == "removed"]
    assert len(live) == 1 and live[0].title == "Normal & Low Grip Condition(s)" and live[0].id_is_pink
    assert len(gone) == 1 and gone[0].article == "B1.5.11" and gone[0].text == ""
    assert gone[0].deleted == "B1.5.11 Rain Hazard If the Official Weather Service predicts ..."
    assert "B1.5.11-2" not in {c.article for c in chunks}


def test_is_struck_ignores_underlines():
    from undercut.regulations.extract import Stroke, is_struck

    glyph = (100.0, 400.0, 106.0, 413.0)  # x0, y0, x1, y1
    assert is_struck(glyph, [Stroke(90.0, 200.0, 407.5)])  # through the middle
    assert not is_struck(glyph, [Stroke(90.0, 200.0, 412.0)])  # underline near the baseline


def test_real_section_b_deleted_wording_is_not_in_text(section_b: dict[str, Chunk]):
    # Issue 09 replaced "in any way that could endanger" (struck through) in B1.6.2.
    c = section_b["B1.6.2"]
    assert "in any way that could endanger" not in c.text
    assert "in any way that could endanger" in c.deleted
    assert "creates an unsafe situation" in c.text
