# Undercut API reference

**In plain words:** This reference covers the HTTP API for searching 2026 FIA Formula 1
stewards' decisions, regulations and guidelines, and for asking questions that are answered
with cited FIA documents. Search returns ranked documents; ask returns a written answer whose
every fact points at a real decision or article.

| Metadata | Value |
| --- | --- |
| Last updated | 2026-12-05 |
| Scope | Current implementation: health, search, ask, race positions, replay |
| Base URL | Live: `https://undercut-api.nilanjan.xyz`; local: `http://127.0.0.1:8000` |
| API version | No version prefix; FastAPI app version `0.1.0` |

Undercut is a non-commercial project, not affiliated with Formula 1 or the FIA.

## Endpoints

Paths are mounted directly, without prefixes. The live API is at
`https://undercut-api.nilanjan.xyz` (HTTPS only; it serves https://undercut.nilanjan.xyz), e.g.
`curl https://undercut-api.nilanjan.xyz/health`. The examples on each page use the local server: start it from
`backend/` with `uv run undercut serve`; the default base URL is `http://127.0.0.1:8000` (`--port` changes
the port, `--reload` restarts on code changes). Postgres and Redis must be running
(`docker compose up -d` at the repo root) and `OPENAI_API_KEY` must be set in the repo-root `.env`.

| Method | Path | Purpose | Costs OpenAI calls |
| --- | --- | --- | --- |
| GET | [/health](health/get-health.md) | Probe Postgres and Redis | No |
| GET | [/search](search/search-documents.md) | Rank documents for a query, no generated answer | 1 embedding, except `mode=keyword` |
| POST | [/ask](ask/ask-question.md) | Answer a question with cited decisions and articles | 1 embedding + 2 chat calls; none when cached |
| GET | [/race-positions](race-positions/get-race-positions.md) | Lap-by-lap positions in a decision's race, with the incident lap | No |
| GET | [/replay](replay/get-replay.md) | Positions and telemetry of the cars around a decision's incident | No |

FastAPI also serves generated interactive docs at `/docs` and the OpenAPI schema at
`/openapi.json`. This reference is the human-written contract; the generated schema has no
behavioural detail.

## Identity and availability

There is no authentication. Any caller can use every endpoint, on the live API too. `uv run undercut serve`
listens on `127.0.0.1` only; the live API runs in Docker behind a Caddy reverse proxy, which sets the client IP
the API sees (`X-Forwarded-For`). The only per-caller control is the
[`/ask` rate limit](ask/ask-question.md#rate-limit-spend-cap-and-caching), keyed by the client IP the server
sees; a daily spend cap on `/ask` applies to all callers together.

All endpoints are available in every environment; there are no development-only routes.

## Document refs

Every document is identified by a `ref`. Refs appear in search results, in answer citations
and as inline `[ref]` markers inside answer text. They are stored as generated database
columns, so the same ref always means the same document.

| Kind | Format | Example |
| --- | --- | --- |
| Stewards' decision | `<season>/<event>/<document number>` | `2026/Las Vegas Grand Prix/64` |
| Regulation article or lettered item | Section letter + article number, item letter appended | `B5.13.2`, `B1.6.3a` |
| Penalty Guidelines row | `PG.<row>` | `PG.61` |
| Driving Standards Guidelines section | `DSG.<letter>` | `DSG.G` |
| International Sporting Code (cited by decisions, not stored as documents) | `ISC …` | `ISC App L Ch IV 2d`, `ISC 12.2.1i` |

Guidelines (`PG.`, `DSG.`) are guidance for the stewards, not regulations. Decision refs
contain spaces and non-ASCII characters (`São Paulo Grand Prix`); URL-encode them if you put
them in a URL.

## Shared request and response conventions

- Send JSON bodies with `Content-Type: application/json`. Successful responses are
  `application/json`.
- JSON bodies accept unknown extra fields and ignore them.
- Query parameters not listed on an endpoint's page are ignored.
- There is no pagination; `/search` returns at most `k` results.
- Every operation finishes before its response; there are no queues or background jobs.
- `HEAD` is not supported: `HEAD /health` returns `405`.
- CORS: browsers may call the API from the origins in `CORS_ORIGINS` (a JSON list in `.env`;
  default `["http://localhost:3000"]`, the `web/` dev server; the live API allows
  `["https://undercut.nilanjan.xyz"]`), with `GET`/`POST` and a
  `Content-Type` header. Other origins get no `Access-Control-Allow-Origin` header, so browsers
  block them; non-browser clients are unaffected.
- There is no request ID or rate-limit header in responses.

## Shared errors

Validation and routing errors use FastAPI's default JSON shape, with a `detail` field.

**Validation errors (422)** list every failed field. `loc` names where the problem is
(`query`, `body`) and which field; `input` echoes the submitted value.

```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["query", "q"],
      "msg": "String should have at least 3 characters",
      "input": "ab",
      "ctx": { "min_length": 3 }
    }
  ]
}
```

| HTTP status | Body | Condition and client action |
| --- | --- | --- |
| 422 | `{"detail": [ … ]}` as above | A missing, too short/long or wrongly typed field; a missing, non-object or malformed JSON body (`type: "json_invalid"` for malformed JSON). Fix the listed fields. |
| 404 | `{"detail": "Not Found"}` | Unknown path. Check the path. |
| 405 | `{"detail": "Method Not Allowed"}` | Known path, wrong method, including `HEAD`. |
| 429 | `{"detail": "limit reached: 5 new questions at once, then 30 per hour; try again in a few minutes"}` | `/ask` only: this IP used its burst of uncached questions (5, refilled at 30 an hour). Wait a few minutes or ask a cached question. |
| 503 | `{"detail": "…"}` | `/ask` only: today's spend cap is reached, or Redis is down so it can't be checked. See [ask errors](ask/ask-question.md#error-responses). |
| 500 | Plain text `Internal Server Error` (`text/plain`) | Database, Redis (for `/health`), OpenAI or an unexpected failure. Details are withheld. Retry later; the endpoints write nothing permanent, so retries are safe. |

Endpoint-specific errors are on each page.

## Known discrepancies

- **500 responses are plain text**, not JSON. Clients must not assume every error body has
  `detail`. Check the status and content type first.
- **`/health` returns 500, not 503, when a dependency is down**, and it fails when Redis is
  down even though `/search` keeps working without Redis.
- **Redis outages are handled differently per step:** the `/ask` cache and rate limit fail open
  (skipped), but the spend cap fails closed, so `/ask` returns 503 until Redis is back.
- **The rate limit uses the client IP uvicorn reports.** The Docker image runs uvicorn with
  `--proxy-headers`, so behind Caddy it is the caller's IP from `X-Forwarded-For`. `uv run undercut serve`
  has no proxy in front and uses the connecting IP. Callers behind one shared IP (an office, a campus)
  share one limit.

## Data behaviour and privacy

- `/race-positions` and `/replay` serve data downloaded beforehand from Jolpica and OpenF1
  (community APIs; OpenF1's comes from F1's timing feed). No request reaches them at query time.
- Answers come only from documents in the local database: 2026 stewards' decisions scraped from
  fia.com, the 2026 regulations (Sections A–F) and the two stewards' guideline documents. Events
  not yet scraped (for example a race after the last scrape) are unknown to the API, and
  answers say so rather than guess.
- `/search` (in `vector` and `hybrid` mode) and `/ask` send the question text to OpenAI.
  Do not put personal data in questions.
- `/ask` responses, including the question text, are stored in Redis for 24 hours. The cache key
  is a SHA-256 hash of the lower-cased question.
- Uvicorn's access log records request paths and query strings, so `/search` queries appear in
  the server log; `/ask` bodies do not.
- After the data is re-ingested, re-embedded or re-extracted, the answer cache must be cleared,
  or old answers are served for up to a day (see `CLAUDE.md`, API section).

## Suggested client workflow

1. Call [/health](health/get-health.md) once to confirm Postgres and Redis are up.
2. Send the user's question to [/ask](ask/ask-question.md). Render `answer`, turning each
   inline `[ref]` into a link: decision refs to the matching `cited_decisions[].url` (the FIA
   PDF), article refs as labels.
3. For each cited decision, call [/replay](replay/get-replay.md) and
   [/race-positions](race-positions/get-race-positions.md); show a replay or position chart for each
   that returns `200`.
4. For a "show me the sources" view, or when an answer is thin, call
   [/search](search/search-documents.md) with the same text to list the ranked documents.
5. Handle `429` and `503` by telling the user to wait (a few minutes, or until midnight UTC for the
   daily budget); cached repeats of earlier questions still work.

## Evidence

The reference is grounded in the [app wiring](../../backend/src/undercut/server/main.py),
[routes](../../backend/src/undercut/server/routes/), [request/response models](../../backend/src/undercut/server/schemas.py),
[answer cache](../../backend/src/undercut/server/answer_cache.py), [rate limit](../../backend/src/undercut/server/rate_limit.py),
[spend cap](../../backend/src/undercut/server/spend_cap.py),
[search](../../backend/src/undercut/search.py), [answer pipeline](../../backend/src/undercut/answer.py) and
[settings](../../backend/src/undercut/config.py). [API tests](../../backend/tests/test_api.py) cover caching,
rate limiting, the spend cap, validation and Redis outages with fakes. Error shapes and edge cases on these pages
were checked against the running app on 2026-11-30; the 503s on 2026-12-04.

## Changelog

| Date | Change |
| --- | --- |
| 2026-12-05 | ask: rate limit is now a token bucket (5 at once, refilled at 30 an hour); new 429 message. |
| 2026-12-04 | Live base URL `https://undercut-api.nilanjan.xyz`; its CORS origin and proxy setup. |
| 2026-12-04 | New endpoint: [/replay](replay/get-replay.md) (OpenF1 incident replays). |
| 2026-12-04 | New endpoint: [/race-positions](race-positions/get-race-positions.md) (Jolpica lap data). |
| 2026-12-04 | CORS for the origins in `CORS_ORIGINS` (the `web/` app). |
| 2026-12-04 | Evidence links point to `backend/` (folder renamed from `api/`). |
| 2026-12-04 | ask: daily spend cap (503); Redis down now refuses new questions. |
| 2026-12-04 | ask: answer model is now `gpt-5.4` (`ANSWER_MODEL`). |
| 2026-11-30 | Created the API reference (health, search, ask) from the implementation and live checks; replaces the single-page `docs/api.md`. |
