from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from undercut.config import get_settings
from undercut.db import get_session, redis_ping

app = FastAPI(
    title="Undercut",
    description="Precedent finder for stewards' decisions. Non-commercial; not affiliated with Formula 1.",
    version="0.1.0",
)


@app.get("/health")
def health(session: Session = Depends(get_session)) -> dict[str, str]:
    session.execute(text("select 1"))
    redis_ping(get_settings().redis_url)
    return {"status": "ok", "postgres": "ok", "redis": "ok"}
