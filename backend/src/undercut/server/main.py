"""The FastAPI app: wires the route modules together. Endpoints are documented in docs/api.md.

Layout: `routes/` (one router per resource), `schemas.py` (request/response models),
`answer_cache.py` and `rate_limit.py` (Redis-backed, fail open). Business logic stays in
`undercut.search` and `undercut.answer`; routes only translate HTTP to those calls.
"""

from fastapi import FastAPI

from undercut.server.routes import ask, health, search

app = FastAPI(
    title="Undercut",
    description="Precedent finder for stewards' decisions. Non-commercial; not affiliated with Formula 1.",
    version="0.1.0",
)
for module in (health, search, ask):
    app.include_router(module.router)
