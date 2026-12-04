"""The FastAPI app: wires the route modules together. Endpoints are documented in docs/api/.

Layout: `routes/` (one router per resource), `schemas.py` (request/response models),
`answer_cache.py` and `rate_limit.py` (Redis-backed, fail open). Business logic stays in
`undercut.search` and `undercut.answer`; routes only translate HTTP to those calls.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from undercut.config import get_settings
from undercut.server.routes import ask, health, race_positions, replay, search

app = FastAPI(
    title="Undercut",
    description="Precedent finder for stewards' decisions. Non-commercial; not affiliated with Formula 1.",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
for module in (health, search, ask, race_positions, replay):
    app.include_router(module.router)
