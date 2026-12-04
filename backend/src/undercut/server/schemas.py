"""Request and response models for the HTTP API (see docs/api.md)."""

from datetime import datetime

from pydantic import BaseModel, Field

from undercut.replays import Timing


class HealthResponse(BaseModel):
    status: str
    postgres: str
    redis: str


class SearchHit(BaseModel):
    kind: str  # decision | regulation | guideline
    ref: str
    title: str | None
    score: float
    articles: list[str]


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class CitedDecision(BaseModel):
    ref: str  # "2026/Las Vegas Grand Prix/64"
    title: str | None
    url: str | None  # the FIA PDF


class AskResponse(BaseModel):
    question: str
    answer: str  # inline citations as [ref]
    cited_decisions: list[CitedDecision]
    cited_articles: list[str]
    cached: bool = False


class CarPositions(BaseModel):
    car_number: int
    driver_code: str  # "LEC"
    involved: bool  # the decision's car or a car its Fact names
    positions: list[int]  # position at the end of lap 1, 2, ...; shorter if the car retired


class RacePositions(BaseModel):
    ref: str
    event: str
    laps: int
    incident_lap: int | None  # from the OpenF1 replay, else a lap the decision states
    cars: list[CarPositions]  # finishing order


class ReplayPositions(BaseModel):
    t: list[float]  # seconds from the incident
    x: list[int]
    y: list[int]


class ReplayTelemetry(BaseModel):
    t: list[float]
    speed: list[int]  # km/h
    throttle: list[int]  # %
    brake: list[int]  # 0 or 100
    gear: list[int]


class ReplayCar(BaseModel):
    car_number: int
    driver_code: str
    pos: ReplayPositions
    tel: ReplayTelemetry


class ReplayResponse(BaseModel):
    ref: str
    at: datetime  # the incident, UTC, from race control
    message: str  # the race control message it was matched to
    turn: int | None
    lap: int | None  # the decision's first car's lap at `at`
    timing: Timing  # what `at` is (replays.Timing)
    track: list[list[int]]  # [[x, y], ...] one lap; empty if no outline is stored
    cars: list[ReplayCar]
