"""Request and response models for the HTTP API (see docs/api.md)."""

from pydantic import BaseModel, Field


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
