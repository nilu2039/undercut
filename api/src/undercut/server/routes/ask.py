from fastapi import APIRouter, Request

from undercut import answer
from undercut.server import answer_cache, rate_limit
from undercut.server.schemas import AskRequest, AskResponse, CitedDecision

router = APIRouter(tags=["ask"])


@router.post("/ask")
def ask(body: AskRequest, request: Request) -> AskResponse:
    """A cited answer. Cached answers are returned first and don't count towards the rate limit."""
    if cached := answer_cache.get(body.question):
        return cached
    rate_limit.enforce(request)

    result = answer.ask(body.question)
    response = AskResponse(
        question=body.question,
        answer=result.answer,
        cited_decisions=[CitedDecision(**vars(d)) for d in result.cited_decisions],
        cited_articles=result.cited_articles,
    )
    answer_cache.put(response)
    return response
