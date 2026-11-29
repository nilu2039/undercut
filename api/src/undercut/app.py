from fastapi import Depends, FastAPI
from redis import Redis
from sqlalchemy import text
from sqlalchemy.orm import Session

from undercut.config import get_settings
from undercut.db import get_session

app = FastAPI(
    title="Undercut",
    description="Precedent finder for stewards' decisions. Non-commercial; not affiliated with Formula 1.",
    version="0.1.0",
)


@app.get("/health")
def health(session: Session = Depends(get_session)) -> dict[str, str]:
    session.execute(text("select 1"))
    Redis.from_url(get_settings().redis_url).ping()
    return {"status": "ok", "postgres": "ok", "redis": "ok"}
