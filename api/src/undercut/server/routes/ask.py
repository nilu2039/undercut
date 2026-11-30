from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from undercut import answer, db
from undercut.server import answer_cache, rate_limit
from undercut.server.schemas import AskRequest, AskResponse, CitedDecision

router = APIRouter(tags=["ask"])

_CITED_SQL = text("""
    SELECT season::text || '/' || event || '/' || doc_number AS ref, title, source_url FROM decisions
    WHERE season::text || '/' || event || '/' || doc_number = ANY(CAST(:refs AS text[]))
""")


@router.post("/ask")
def ask(body: AskRequest, request: Request, session: Session = Depends(db.get_session)) -> AskResponse:
    """A cited answer. Cached answers are returned first and don't count towards the rate limit."""
    if cached := answer_cache.get(body.question):
        return cached
    rate_limit.enforce(request)

    result = answer.ask(body.question)
    rows = {r.ref: r for r in session.execute(_CITED_SQL, {"refs": result.cited_docs})}
    response = AskResponse(
        question=body.question,
        answer=result.answer,
        cited_decisions=[
            CitedDecision(
                ref=ref,
                title=rows[ref].title if ref in rows else None,
                url=rows[ref].source_url if ref in rows else None,
            )
            for ref in result.cited_docs
        ],
        cited_articles=result.cited_articles,
    )
    answer_cache.put(response)
    return response
