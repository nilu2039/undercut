from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from undercut import db
from undercut.config import get_settings
from undercut.server.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health")
def health(session: Session = Depends(db.get_session)) -> HealthResponse:
    session.execute(text("select 1"))
    db.redis_ping(get_settings().redis_url)
    return HealthResponse(status="ok", postgres="ok", redis="ok")
