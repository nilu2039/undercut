from typing import Literal

from fastapi import APIRouter, Query

from undercut import search as retrieval
from undercut.server.schemas import SearchHit

router = APIRouter(tags=["search"])


@router.get("/search")
def search(
    q: str = Query(min_length=3, max_length=500),
    k: int = Query(10, ge=1, le=50),
    mode: Literal["keyword", "vector", "hybrid"] = "hybrid",
) -> list[SearchHit]:
    """Ranked documents for a query; retrieval only, no generated answer."""
    return [SearchHit(**vars(hit)) for hit in retrieval.search(q, k, mode)]
