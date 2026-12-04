"""API tests with Redis and the model replaced by fakes (no services needed)."""

import datetime as dt
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages.ai import UsageMetadata

from undercut import answer, db, laps, replays, search
from undercut.answer import CitedDecision, Result, Scope
from undercut.config import get_settings
from undercut.search import Hit
from undercut.server import spend_cap
from undercut.server.main import app

LV64 = "2026/Las Vegas Grand Prix/64"


CALLS: list[str] = []  # questions that reached the model (reset per test)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    store: dict[str, str] = {}
    counts: dict[str, int] = {}
    CALLS.clear()

    def take_token(key: str, capacity: int, refill_per_second: float) -> bool:  # no refill within a test
        counts[key] = counts.get(key, 0) + 1
        return counts[key] <= capacity

    def ask(question: str, k: int = 12) -> Result:
        CALLS.append(question)
        cited = [
            CitedDecision(LV64, "Infringement - Car 6 - Driving unnecessarily slowly", "https://example/64.pdf")
        ]
        return Result(
            question,
            f"Hadjar got 10 s [{LV64}].",
            cited,
            ["B5.13.2"],
            [],
            Scope(offence_types=[], events=[], drivers=[]),
        )

    def cache_set(key: str, value: str, ttl_seconds: int) -> None:
        store[key] = value

    def add_amount(key: str, amount: float, ttl_seconds: int) -> float:
        store[key] = str(float(store.get(key, 0)) + amount)
        return float(store[key])

    monkeypatch.setattr(db, "cache_get", store.get)
    monkeypatch.setattr(db, "cache_set", cache_set)
    monkeypatch.setattr(db, "take_token", take_token)
    monkeypatch.setattr(db, "add_amount", add_amount)
    monkeypatch.setattr(answer, "ask", ask)
    yield TestClient(app)


def test_ask_answers_then_serves_from_cache(client: TestClient) -> None:
    first = client.post("/ask", json={"question": "What did Hadjar get in Vegas?"})
    assert first.status_code == 200
    body = first.json()
    assert body["cited_decisions"] == [
        {
            "ref": LV64,
            "title": "Infringement - Car 6 - Driving unnecessarily slowly",
            "url": "https://example/64.pdf",
        }
    ]
    assert body["cited_articles"] == ["B5.13.2"] and body["cached"] is False

    again = client.post("/ask", json={"question": "  what did HADJAR get in vegas? "})
    assert again.json()["cached"] is True
    assert len(CALLS) == 1


def test_ask_rate_limit(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ask_burst", 2)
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


def test_ask_refuses_when_redis_is_down(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def down(*args: Any) -> Any:
        raise ConnectionError("redis down")

    for name in ("cache_get", "cache_set", "take_token", "add_amount"):
        monkeypatch.setattr(db, name, down)
    res = client.post("/ask", json={"question": "What did Hadjar get in Vegas?"})
    assert res.status_code == 503 and CALLS == []  # the spend cap can't be checked, so no model call


def test_ask_daily_spend_cap(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ask_daily_spend_cap_usd", 1.0)
    assert client.post("/ask", json={"question": "What did Hadjar get in Vegas?"}).status_code == 200
    db.add_amount(spend_cap.key(), 1.0, 60)  # today's spend reaches the cap
    res = client.post("/ask", json={"question": "Why did Hamilton get a penalty?"})
    assert res.status_code == 503 and "budget" in res.json()["detail"]
    assert len(CALLS) == 1
    # cached answers are still served
    assert client.post("/ask", json={"question": "What did Hadjar get in Vegas?"}).json()["cached"] is True


def test_spend_cap_prices_tokens() -> None:
    def usage(i: int, o: int) -> UsageMetadata:
        return {"input_tokens": i, "output_tokens": o, "total_tokens": i + o}

    assert spend_cap.dollars({"gpt-5.4-2026-03-05": usage(1_000_000, 100_000)}) == pytest.approx(4.0)
    assert spend_cap.dollars({"gpt-5.4-mini-2026-03-17": usage(1_000_000, 0)}) == pytest.approx(0.75)
    assert spend_cap.dollars({"unknown-model": usage(1_000_000, 0)}) == pytest.approx(5.0)  # dearest price


def test_cors_allows_the_web_app_only(client: TestClient) -> None:
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    ok = client.options("/ask", headers={"Origin": "http://localhost:3000", **preflight})
    assert ok.status_code == 200
    assert ok.headers["access-control-allow-origin"] == "http://localhost:3000"
    other = client.options("/ask", headers={"Origin": "https://evil.example", **preflight})
    assert "access-control-allow-origin" not in other.headers


def test_race_positions(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    cars = [laps.CarPositions(16, "LEC", True, [2, 1]), laps.CarPositions(30, "LAW", True, [1, 2])]
    found = laps.RacePositions("2026/São Paulo Grand Prix/79", "São Paulo Grand Prix", 2, 2, cars)

    def race_positions(ref: str) -> laps.RacePositions | None:
        return found if ref == found.ref else None

    monkeypatch.setattr(laps, "race_positions", race_positions)

    ok = client.get("/race-positions", params={"ref": found.ref})
    assert ok.status_code == 200
    assert ok.json()["incident_lap"] == 2
    assert ok.json()["cars"][0] == {
        "car_number": 16,
        "driver_code": "LEC",
        "involved": True,
        "positions": [2, 1],
    }
    missing = client.get("/race-positions", params={"ref": "2026/São Paulo Grand Prix/1"})
    assert missing.status_code == 404
    assert missing.json() == {"detail": "no race positions for this decision"}


def test_replay(monkeypatch: pytest.MonkeyPatch, client: TestClient) -> None:
    car = {
        "car_number": 16,
        "driver_code": "LEC",
        "pos": {"t": [-0.2, 0.1], "x": [-3228, -3240], "y": [-147, -150]},
        "tel": {"t": [0.0], "speed": [131], "throttle": [1], "brake": [100], "gear": [2]},
    }
    at = dt.datetime(2026, 11, 8, 18, 36, 34, tzinfo=dt.UTC)
    found = replays.ReplayView(
        "2026/São Paulo Grand Prix/79", at, "TURN 12 …", 12, 69, "race_control", [[0, 0], [1, 1]], [car]
    )

    def replay(ref: str) -> replays.ReplayView | None:
        return found if ref == found.ref else None

    monkeypatch.setattr(replays, "replay", replay)
    ok = client.get("/replay", params={"ref": found.ref})
    assert ok.status_code == 200
    assert ok.json()["at"] == "2026-11-08T18:36:34Z"
    assert ok.json()["cars"] == [car]
    assert ok.json()["timing"] == "race_control"
    missing = client.get("/replay", params={"ref": "2026/São Paulo Grand Prix/1"})
    assert (missing.status_code, missing.json()) == (404, {"detail": "no replay for this decision"})
