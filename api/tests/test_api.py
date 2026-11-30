"""API tests with Redis, the database and the model replaced by fakes (no services needed)."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from undercut import answer, db, search
from undercut.answer import Result, Scope
from undercut.config import get_settings
from undercut.search import Hit
from undercut.server.main import app

LV64 = "2026/Las Vegas Grand Prix/64"


class FakeSession:
    def execute(self, *args: Any, **kwargs: Any) -> list[Any]:
        return []  # no titles/URLs for cited decisions


def fake_session() -> Iterator[FakeSession]:
    yield FakeSession()


CALLS: list[str] = []  # questions that reached the model (reset per test)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    store: dict[str, str] = {}
    counts: dict[str, int] = {}
    CALLS.clear()

    def count_hit(key: str, window_seconds: int) -> int:
        counts[key] = counts.get(key, 0) + 1
        return counts[key]

    def ask(question: str, k: int = 12) -> Result:
        CALLS.append(question)
        return Result(
            question, f"Hadjar got 10 s [{LV64}].", [LV64], ["B5.13.2"], [], Scope(offence_types=[], events=[])
        )

    def cache_set(key: str, value: str, ttl_seconds: int) -> None:
        store[key] = value

    monkeypatch.setattr(db, "cache_get", store.get)
    monkeypatch.setattr(db, "cache_set", cache_set)
    monkeypatch.setattr(db, "count_hit", count_hit)
    monkeypatch.setattr(answer, "ask", ask)
    app.dependency_overrides[db.get_session] = fake_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_ask_answers_then_serves_from_cache(client: TestClient) -> None:
    first = client.post("/ask", json={"question": "What did Hadjar get in Vegas?"})
    assert first.status_code == 200
    body = first.json()
    assert body["cited_decisions"] == [{"ref": LV64, "title": None, "url": None}]
    assert body["cited_articles"] == ["B5.13.2"] and body["cached"] is False

    again = client.post("/ask", json={"question": "  what did HADJAR get in vegas? "})
    assert again.json()["cached"] is True
    assert len(CALLS) == 1


def test_ask_rate_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ask_limit_per_hour", 2)
    codes = [client.post("/ask", json={"question": f"question number {i}"}).status_code for i in range(3)]
    assert codes == [200, 200, 429]


def test_ask_validates_question(client: TestClient) -> None:
    assert client.post("/ask", json={"question": "hi"}).status_code == 422


def test_search(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_search(question: str, k: int = 10, mode: str = "hybrid") -> list[Hit]:
        return [Hit("decision", LV64, "Driving unnecessarily slowly", 0.5, ["B5.13.2"])]

    monkeypatch.setattr(search, "search", fake_search)
    res = client.get("/search", params={"q": "safety car slow", "k": 5})
    assert res.status_code == 200 and res.json()[0]["ref"] == LV64
    assert client.get("/search", params={"q": "safety car", "mode": "semantic"}).status_code == 422


def test_ask_works_when_redis_is_down(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def down(*args: Any) -> Any:
        raise ConnectionError("redis down")

    for name in ("cache_get", "cache_set", "count_hit"):
        monkeypatch.setattr(db, name, down)
    res = client.post("/ask", json={"question": "What did Hadjar get in Vegas?"})
    assert res.status_code == 200 and res.json()["cached"] is False
