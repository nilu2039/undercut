"""Eval scoring (no database: hits are built by hand)."""

from undercut.answer import cost
from undercut.evals import compare, mean, score
from undercut.search import Hit

LV64 = "2026/Las Vegas Grand Prix/64"


def hit(ref: str, *articles: str, kind: str = "decision") -> Hit:
    return Hit(kind, ref, None, 0.1, list(articles))


def test_score_docs_articles_and_rank() -> None:
    item = {
        "id": "q",
        "type": "decision_lookup",
        "expected_docs": [LV64],
        "expected_articles": ["B5.13.2", "PG.61"],
    }
    hits = [hit("2026/Las Vegas Grand Prix/62", "ISC 12.4.1e"), hit(LV64, "B5.13.2")]
    s = score(item, hits)
    assert (s.doc_recall, s.article_recall, s.rr) == (1.0, 0.5, 0.5)


def test_article_chunk_covers_lettered_item_and_no_docs_is_none() -> None:
    item = {"id": "q", "expected_docs": [], "expected_articles": ["B1.6.3a"]}
    s = score(item, [hit("B1.6.3", "B1.6.3", kind="regulation")])
    assert (s.doc_recall, s.article_recall, s.rr) == (None, 1.0, 1.0)
    # "B1.6.31" is a different article, not an item of B1.6.3
    assert score({"id": "q", "expected_articles": ["B1.6.31"]}, [hit("B1.6.3", "B1.6.3")]).rr == 0.0


def test_mean_skips_missing() -> None:
    assert mean([1.0, None, 0.0]) == 0.5
    assert mean([None]) is None


def test_compare_extraction_ignores_penalty_value() -> None:
    label = {
        "offence_type": "yellow_flags",
        "penalty_type": "stop_and_go",
        "penalty_points": 2,
        "outcome": "penalty",
    }
    got = {**label, "penalty_value": "anything", "penalty_points": None}
    assert compare(label, got) == ["penalty_points"]


def test_practice_start_title_rule() -> None:
    from undercut.decisions.extract import Extraction, apply_title_rules

    got = Extraction(
        offence_type="race_director_instructions",
        penalty_type="reprimand",
        penalty_value="driving reprimand",
        penalty_points=None,
        outcome="penalty",
    )
    title = "Infringement - Car 27 - Failure to follow Race Directors Instruction - Practice Start"
    assert apply_title_rules(title, got).offence_type == "start_procedure"


def test_cost_matches_longest_model_prefix() -> None:
    assert cost("gpt-5.4-mini-2026-03-17", 1_000_000, 0) == 0.75  # not gpt-5.4's price
    assert cost("gpt-5.4-2026-03-05", 0, 1_000_000) == 15.0
    assert cost("some-other-model", 10, 10) is None
