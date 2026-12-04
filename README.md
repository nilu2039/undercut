# Undercut

A precedent finder for Formula 1 stewards' decisions: ask about an incident, get similar past
decisions, the penalties given, and whether they were consistent — every answer cited to FIA
document numbers and regulation articles.

> Non-commercial project. Not affiliated with, endorsed by, or connected to Formula 1,
> the FIA, or any team. "Formula 1" and "F1" are trademarks of Formula One Licensing B.V.
> Source documents are published by the FIA at fia.com.

## Layout

```
backend/    Python package `undercut`: ingestion pipelines, database, FastAPI app
web/        Next.js front end (ask page)
docs/       Design decisions (e.g. parser-choice.md)
docker-compose.yml   Postgres + pgvector, Redis
```

## Setup

```bash
cp .env.example .env
docker compose up -d --wait
cd backend
uv sync
uv run alembic upgrade head
```

Regulation and guideline PDFs go in `backend/data/raw/regulations/<season>/` and
`backend/data/raw/guidelines/` (not committed).

## Commands

```bash
uv run undercut scrape --season 2026            # download new stewards' decisions (safe to re-run; --all for every document)
uv run undercut scrape --event "Las Vegas" --dry-run
uv run undercut ingest-regs                     # regulations + guidelines -> Postgres (safe to re-run)
uv run undercut ingest-decisions                # downloaded stewards' decisions -> Postgres (safe to re-run)
uv run undercut fetch-laps                      # lap-by-lap race positions from Jolpica (after each race)
uv run undercut fetch-replays                   # incident replays from OpenF1 (after a race weekend, not during a session)
uv run undercut serve                           # FastAPI on :8000, /health
(cd web && npm install && npm run dev)          # front end on :3000, calls the API on :8000
uv run pytest
uv run pyright                                  # type check (same engine as VS Code Pylance)
```
