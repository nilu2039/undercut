"""Answer helpers that need no database or model."""

from undercut.answer import keep_known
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
