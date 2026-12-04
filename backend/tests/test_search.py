"""Hybrid fusion logic, with keyword and vector search replaced by fixed lists (no database)."""

from collections.abc import Callable

import pytest

from undercut import search
from undercut.search import Hit


def hits(*refs: str) -> list[Hit]:
    return [Hit("decision", ref, None, 1.0, []) for ref in refs]


def fixed(*refs: str) -> Callable[[str, int], list[Hit]]:
    """A stand-in for keyword_search / vector_search."""

    def run(question: str, k: int = 10) -> list[Hit]:
        return hits(*refs)

    return run


def test_hybrid_rewards_agreement(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(search, "keyword_search", fixed("a", "b", "c"))
    monkeypatch.setattr(search, "vector_search", fixed("c", "d", "b"))
    fused = search.hybrid_search("q", k=3)
    # b (ranks 2+3) and c (3+1) appear in both lists, so they beat a (1) and d (2)
    assert [h.ref for h in fused] == ["c", "b", "a"]
    assert fused[0].score == pytest.approx(1 / 63 + 1 / 61)


def test_unknown_mode() -> None:
    with pytest.raises(ValueError):
        search.search("q", mode="semantic")
