"""Answer helpers that need no database or model."""

from undercut.answer import inline_refs, keep_known, normalise_citation
from undercut.evals import citation_recall


def test_keep_known_drops_unretrieved_and_duplicates() -> None:
    known = {"2026/Las Vegas Grand Prix/64", "B5.13.2"}
    cited = ["B5.13.2", "B9.9.9", "B5.13.2", "2026/Las Vegas Grand Prix/64"]
    assert keep_known(cited, known) == ["B5.13.2", "2026/Las Vegas Grand Prix/64"]


def test_citation_recall_counts_parent_article_for_items() -> None:
    item = {
        "expected_docs": ["2026/Las Vegas Grand Prix/64", "2026/Canadian Grand Prix/98"],
        "expected_articles": ["B1.6.3a"],
    }
    assert citation_recall(item, ["2026/Las Vegas Grand Prix/64"], ["B1.6.3"]) == (0.5, 1.0)
    assert citation_recall({}, [], []) == (None, None)


def test_normalise_citation_to_stored_form() -> None:
    assert normalise_citation("B5.13.2(b)") == "B5.13.2b"
    assert normalise_citation("B5.13.2a.") == "B5.13.2a"
    assert normalise_citation("PG.61") == "PG.61"  # guideline refs are left alone
    assert normalise_citation("ISC App L Ch IV 2d") == "ISC App L Ch IV 2d"


def test_keep_known_accepts_item_of_known_article() -> None:
    assert keep_known(["B5.13.2(b)", "B5.13.3a"], {"B5.13.2"}) == ["B5.13.2b"]


def test_inline_refs_splits_bracket_groups() -> None:
    text = "Fined [2026/Las Vegas Grand Prix/64] under [B5.13.2(b)]; see [PG.42, PG.43; PG.44]."
    assert inline_refs(text) == ["2026/Las Vegas Grand Prix/64", "B5.13.2(b)", "PG.42", "PG.43", "PG.44"]
