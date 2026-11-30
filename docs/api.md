# Undercut API

HTTP API for searching 2026 FIA Formula 1 stewards' decisions, regulations and guidelines, and for
asking questions that are answered with cited FIA documents. Source: `api/src/undercut/server/`
(`main.py` wires the routers in `routes/`; models in `schemas.py`).

Non-commercial; not affiliated with Formula 1 or the FIA.

## Running it

From `api/`, with Postgres and Redis running (`docker compose up -d` at the repo root) and
`OPENAI_API_KEY` set in the repo-root `.env`:

```bash
uv run undercut serve
```

The API listens on `http://localhost:8000` (`--port` to change, `--reload` for development).
FastAPI also serves interactive docs generated from the code at `/docs` (Swagger UI) and the
OpenAPI schema at `/openapi.json`.

## Endpoints

| Method | Path | What it does | Costs OpenAI calls |
|---|---|---|---|
| `GET` | `/health` | Checks Postgres and Redis | No |
| `GET` | `/search` | Ranked documents for a query, no generated answer | Yes, 1 embedding (except `mode=keyword`) |
| `POST` | `/ask` | A cited answer to a question | Yes, 1 embedding + 2 chat calls (none when cached) |

### Document refs

Every document is identified by a `ref`, used in search results, answer citations and the inline
`[ref]` markers inside answers:

| Kind | Format | Example |
|---|---|---|
| Stewards' decision | `<season>/<event>/<document number>` | `2026/Las Vegas Grand Prix/64` |
| Regulation article or item | Section letter + article number, item letter appended | `B5.13.2`, `B1.6.3a` |
| Penalty Guidelines row | `PG.<row>` | `PG.61` |
| Driving Standards Guidelines section | `DSG.<letter>` | `DSG.G` |
| International Sporting Code (cited by decisions) | `ISC …` | `ISC App L Ch IV 2d`, `ISC 12.2.1i` |

Guidelines (`PG.`, `DSG.`) are guidance for the stewards, not regulations.

---

### `GET /health`

Returns `200` when Postgres and Redis both answer; fails with `500` otherwise.

```json
{"status": "ok", "postgres": "ok", "redis": "ok"}
```

---

### `GET /search`

Hybrid search (keyword + vector, merged by reciprocal rank fusion) over decisions, regulation
articles and guideline rows. Retrieval only: no answer is generated.

**Query parameters**

| Name | Type | Default | Rules |
|---|---|---|---|
| `q` | string | required | 3–500 characters |
| `k` | integer | `10` | 1–50 results |
| `mode` | string | `hybrid` | `keyword`, `vector` or `hybrid` |

**Response** `200`: a list of hits, best first.

| Field | Type | Meaning |
|---|---|---|
| `kind` | string | `decision`, `regulation` or `guideline` |
| `ref` | string | Document ref (see above) |
| `title` | string \| null | Decision title, or the article's heading path |
| `score` | number | Ranking score; only comparable within one response |
| `articles` | string[] | For decisions: the articles cited. For chunks: their own ref |

```bash
curl 'http://localhost:8000/search?q=unsafe%20release%20fine&k=3'
```

```json
[
  {
    "kind": "decision",
    "ref": "2026/Bahrain Grand Prix/58",
    "title": "Infringement - Car 27 - Unsafe release",
    "score": 0.0315,
    "articles": ["B1.6.2", "ISC 12.2.1h"]
  }
]
```

**Errors**: `422` when `q` is too short or long, `k` is out of range, or `mode` is unknown.

---

### `POST /ask`

Answers a question from the documents, citing every fact. For questions across decisions
(precedent, consistency, "who got…"), every 2026 decision of the matching offence type is
considered, not just the top search results. Answers only use the documents; when they don't
contain the answer (for example a 2025 race, or an event not yet scraped), the answer says so.

**Request body**

| Field | Type | Rules |
|---|---|---|
| `question` | string | 3–500 characters |

**Response** `200`

| Field | Type | Meaning |
|---|---|---|
| `question` | string | The question as sent |
| `answer` | string | The answer, with inline citations like `[2026/Las Vegas Grand Prix/64]` |
| `cited_decisions` | object[] | Decisions cited: `ref`, `title`, `url` (the FIA PDF; `title`/`url` may be null) |
| `cited_articles` | string[] | Regulation, guideline and ISC refs cited |
| `cached` | boolean | `true` when served from the answer cache |

Every cited ref is a document that was actually given to the model; citations to anything else
are removed before the response is returned.

```bash
curl -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question": "What penalty did Perez get for hitting car 51 in Las Vegas?"}'
```

```json
{
  "question": "What penalty did Perez get for hitting car 51 in Las Vegas?",
  "answer": "Perez received a 5-place grid penalty for the next Race in which he participates for causing a collision with Car 51 in Las Vegas, because the original 10-second time penalty could not be served after he retired from the Race [2026/Las Vegas Grand Prix/61].",
  "cited_decisions": [
    {
      "ref": "2026/Las Vegas Grand Prix/61",
      "title": "Infringement - Car 11 - Causing a collision with Car 51",
      "url": "https://www.fia.com/system/files/decision-document/2026_las_vegas_grand_prix_-_infringement_-_car_11_-_causing_a_collision_with_car_51.pdf"
    }
  ],
  "cited_articles": ["ISC App L Ch IV 2d"],
  "cached": false
}
```

**Caching**: answers are cached in Redis for 24 hours (`ASK_CACHE_TTL_SECONDS`). Questions that
differ only in case or spacing share a cached answer. A cached response returns in milliseconds
and does not count towards the rate limit.

**Rate limit**: each client IP may ask `ASK_LIMIT_PER_HOUR` (default 30) uncached questions per
clock hour.

**Errors**

| Status | When |
|---|---|
| `422` | `question` missing, shorter than 3 or longer than 500 characters |
| `429` | Hourly limit of uncached questions reached for this IP |
| `500` | The model or database failed (for example a missing `OPENAI_API_KEY`) |

If Redis is unavailable, `/ask` still answers, but without caching or rate limiting.

## Configuration

Set in the repo-root `.env`:

| Variable | Default | Used for |
|---|---|---|
| `DATABASE_URL` | local Postgres | Documents, embeddings, extracted penalties |
| `REDIS_URL` | `redis://localhost:6379/0` | Answer cache and rate-limit counters |
| `OPENAI_API_KEY` | none (required) | Embeddings, scope detection and answers |
| `ASK_CACHE_TTL_SECONDS` | `86400` | How long `/ask` answers are cached |
| `ASK_LIMIT_PER_HOUR` | `30` | Uncached `/ask` questions per client IP per hour |

After re-ingesting, re-embedding or re-extracting data, clear the answer cache so stale answers
aren't served (see `CLAUDE.md`, API section).
