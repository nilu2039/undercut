<div align="center">

# Undercut

### Was that a penalty?

**Ask about any on-track incident. Get the stewards' precedents, the penalties handed out and whether
they were consistent, each one cited to its FIA document and regulation article.**

**[Try it at undercut.nilanjan.xyz →](https://undercut.nilanjan.xyz)**

![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Postgres + pgvector](https://img.shields.io/badge/Postgres-pgvector-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![pyright strict](https://img.shields.io/badge/pyright-strict-2C6BED)
![Season](https://img.shields.io/badge/season-2026-ef3b2d)

<img src="docs/media/intro.gif" alt="Asking Undercut what Hadjar got in Las Vegas: the answer cites the decision and article B5.13.2, with a replay of the incident" width="800">

<sub>Full-quality video: <a href="docs/media/intro.mp4">docs/media/intro.mp4</a></sub>

</div>

---

## What it does

Motorsport fans argue about penalties every race weekend: *"he got 5 seconds for that, but last month
someone got nothing?"* The answers are all public, spread across hundreds of FIA PDFs. Undercut reads
them so you don't have to.

- **Finds precedents.** Ask in plain English ("What did drivers get for causing a collision at the
  start?") and get every matching stewards' decision of the season, not just the top few search hits.
- **Checks consistency.** Compares penalties for the same offence across drivers and events, and says
  where they differ.
- **Cites everything.** Every claim links to the FIA decision PDF (`2026/Las Vegas Grand Prix/64`) and
  the regulation article it was decided under (`B5.13.2`). Penalty and Driving Standards Guidelines are
  cited too, marked as guidance, not rules.
- **Shows the incident.** Where timing data exists, the cited decision opens with a replay: both cars on
  a track map, speed, gear, throttle and brake from 10 s before to 6 s after race control noted it,
  plus the lap-by-lap race positions.
- **Says when it doesn't know.** Seasons and events that aren't loaded are refused, not invented.

<table>
<tr>
<td width="50%"><img src="docs/media/landing.png" alt="Landing page: Was that a penalty? with the question box, example questions and a live track map"></td>
<td width="50%"><img src="docs/media/answer-text.png" alt="An answer with inline citations to the decision and article, the sources list and share buttons"></td>
</tr>
<tr>
<td align="center"><sub>Ask the stewards</sub></td>
<td align="center"><sub>A cited answer, with its sources and a share link</sub></td>
</tr>
</table>

<img src="docs/media/answer.png" alt="Stewards' verdict opening with the incident replay: track map with both cars, speed trace and telemetry table">

## What's inside

| | |
|---|---|
| **523** stewards' decisions | every 2026 decision across **22** events, from fia.com |
| **3,944** regulation chunks | 2026 Regulations Sections A–F, article by article, plus the Penalty and Driving Standards Guidelines |
| **186** incident replays | positions and car data from OpenF1, matched to decisions via race control messages |
| **22** races of lap charts | lap-by-lap positions from Jolpica |

## How it works

```mermaid
flowchart LR
    subgraph Ingest
        A[fia.com PDFs] -->|scrape| B[Parse<br/>pymupdf spans]
        B --> C[(Postgres)]
        C -->|embed| D[pgvector 384-d]
        C -->|extract<br/>gpt-5.4-mini| E[offence / penalty / outcome]
        F[OpenF1 + Jolpica] -->|fetch-replays / fetch-laps| C
    end
    subgraph Ask
        Q[Question] --> S[Scope<br/>offence, event, driver]
        S --> T[SQL: every matching decision]
        Q --> H[Hybrid search<br/>FTS + vector, RRF]
        T --> L[gpt-5.4<br/>structured answer]
        H --> L
        L --> V[Citation check:<br/>drop refs not in context]
        V --> R[Answer + cited decisions + articles]
    end
```

1. **Parsing, by hand.** Regulation PDFs are read as positioned text spans, not Markdown: article IDs are
   bold spans at a fixed x-position, changes since the last issue are pink, deleted wording is pink with a
   strikethrough. Decisions are split into header fields (driver, car, session, time) and body (fact,
   decision, reasons). The Penalty Guidelines table becomes one chunk per offence row. See
   [`docs/parser-choice.md`](docs/parser-choice.md).
2. **Structure from text.** A small model labels each decision with one of 25 offence types, 12 penalty
   types and 4 outcomes (31 of 32 hand labels exact).
3. **Scope, then search.** A question is first mapped to offence types, events and drivers, so
   "all track-limits penalties" pulls *every* matching decision from SQL rather than the 12 most similar.
   Hybrid search (Postgres full-text + pgvector, reciprocal rank fusion) adds the rule text and close cases.
4. **Answer with receipts.** The model answers with inline `[ref]` citations. Any ref that wasn't in the
   context it was given is dropped and logged, so a citation always points at a real document.
5. **Replays.** Race control's "INCIDENT INVOLVING CARS … NOTED" and "TRACK LIMITS" messages are matched
   to decisions by session, car, time and turn, and the seconds around them are stored for the player.

## Evaluated, not vibes

Everything is scored against a hand-checked golden set of 41 questions (`backend/evals/golden-set.jsonl`).

| What | Score |
|---|---|
| Search (hybrid, k=10): doc recall / article recall / MRR | 0.64 / 0.90 / 0.61 |
| Answers: cited-decision recall / cited-article recall / answer points covered | 0.98 / 0.92 / 0.83 |
| Extraction: hand labels exactly right | 31 / 32 |
| Out-of-scope questions (other seasons, events not loaded) | refused |

A second model splits each answer into claims and checks each one against the documents the answer was
given; the remaining flags are mostly wrong counts ("only", "all") over long tables. Costs: about
2 cents per uncached answer.

## Run it yourself

You need Docker, [uv](https://docs.astral.sh/uv/), Node 20+ and an OpenAI API key.

```bash
cp .env.example .env              # then add OPENAI_API_KEY
docker compose up -d --wait       # Postgres + pgvector, Redis
cd backend
uv sync
uv run alembic upgrade head
```

Load the data (regulation and guideline PDFs go in `backend/data/raw/regulations/<season>/` and
`backend/data/raw/guidelines/`; they aren't committed):

```bash
uv run undercut scrape --season 2026     # stewards' decisions from fia.com (polite: ~1 s between requests)
uv run undercut ingest-regs              # regulations + guidelines
uv run undercut ingest-decisions         # decisions
uv run undercut embed                    # vectors for both
uv run undercut extract                  # offence / penalty / outcome labels
uv run undercut fetch-laps               # race positions (Jolpica)
uv run undercut fetch-replays            # incident replays (OpenF1; not during a live session)
```

Ask from the terminal, or start the API and the site:

```bash
uv run undercut ask "Were track limits penalties consistent this season?"
uv run undercut serve                    # API on :8000
cd ../web && npm install && npm run dev  # site on :3000
```

<details>
<summary><b>All commands</b></summary>

| Command | What it does |
|---|---|
| `scrape` | Download stewards' decision PDFs for a season (skips ones already in the manifest) |
| `ingest-regs` | Parse regulation and guideline PDFs into chunks and change records |
| `ingest-decisions` | Load downloaded decisions into the database (safe to re-run) |
| `fetch-laps` | Store lap-by-lap race positions from Jolpica |
| `fetch-replays` | Store OpenF1 incident replays for decisions that have none |
| `embed` | Embed chunks and decisions that have no embedding yet |
| `extract` | LLM-extract offence, penalty and outcome for new decisions |
| `ask` | Answer a question with cited refs |
| `eval` | Score search: recall@k and MRR |
| `eval-answers` | Score answers: cited docs/articles, answer points, optional claims check (costs money) |
| `eval-extraction` | Score extraction against hand labels |
| `serve` | Run the FastAPI app |

</details>

## Deploy

The live site runs the API on a VPS and the front end on Vercel.

**API.** It runs on a VPS with Docker: [`compose.prod.yaml`](compose.prod.yaml) starts the API, Postgres and
Redis without publishing any ports. A Caddy reverse proxy, shared with other apps on the server, reaches the
API over an external Docker network called `web` (alias `undercut-api`) and gets its HTTPS certificate
automatically. The server keeps its own `.env` with `POSTGRES_PASSWORD`, `OPENAI_API_KEY`, `CORS_ORIGINS`
(a JSON list holding the site's origin) and optionally `ASK_DAILY_SPEND_CAP_USD` (dollars a day, default 2). [`deploy.sh`](deploy.sh) does the updates:

```bash
./deploy.sh          # code: copy backend/ to the server, rebuild, restart, check /health
./deploy.sh --data   # also replace the server's database with yours and clear cached answers
```

After a race weekend, run the scrape → `fetch-replays` steps above locally, then `./deploy.sh --data`. The
restore runs in one transaction, so the server keeps its old data if it fails. Set `DEPLOY_HOST` (an SSH host,
default `hushmark`) and `API_URL` to deploy somewhere else.

**Front end.** It's a Vercel project with Root Directory `web`. Set these environment variables in Vercel;
both are fixed at build time, so redeploy after changing them:

| Variable | Value |
|---|---|
| `NEXT_PUBLIC_API_URL` | The API's URL, e.g. `https://undercut-api.nilanjan.xyz` |
| `NEXT_PUBLIC_SITE_URL` | The site's own URL, used for link previews, e.g. `https://undercut.nilanjan.xyz` |

Pushes that don't touch `web/` skip the Vercel build ([`web/vercel.json`](web/vercel.json)).

## API

| Endpoint | |
|---|---|
| `GET /health` | Database and Redis status |
| `GET /search?q=&k=&mode=` | Keyword, vector or hybrid search hits |
| `POST /ask` | Cited answer (cached for a day, 30 new questions per IP per hour, daily spend cap) |
| `GET /replay?ref=` | Incident replay for a decision |
| `GET /race-positions?ref=` | Lap-by-lap positions for a race decision |

Full reference with real examples: [`docs/api/`](docs/api/README.md).

## Project layout

```
backend/            Python 3.12 package `undercut` (uv)
  src/undercut/     parsing, decisions, regulations, search, answer, replays, laps, server/
  evals/            golden set and extraction labels
  migrations/       Alembic
web/                Next.js 16, Tailwind v4, shadcn/ui, React Query, zod (design guide: web/DESIGN.md)
docs/               API reference, parser notes, media
docker-compose.yml  Postgres 17 + pgvector, Redis 7
```

## Development

From `backend/`, all of these must pass before a commit:

```bash
uv run ruff check src tests && uv run ruff format src tests
uv run pyright                    # strict mode, 0 errors
uv run pytest -q -p no:warnings
uv run alembic check
```

From `web/`: `npm run lint`, `npx tsc --noEmit`, `npm test`, `npm run build`.

## Data sources and thanks

- Stewards' decisions, regulations and guidelines: published by the FIA at [fia.com](https://www.fia.com).
- Incident positions and car data: [OpenF1](https://openf1.org).
- Race lap positions: [Jolpica](https://github.com/jolpica/jolpica-f1) (Ergast-compatible).

## License

Code: [MIT](LICENSE). The FIA documents and third-party data it reads keep their own terms.

---

<sub>Non-commercial project. Not affiliated with, endorsed by, or connected to Formula 1, the FIA, or
any team. "Formula 1" and "F1" are trademarks of Formula One Licensing B.V. Answers are generated by a
language model and may contain mistakes: check the linked FIA documents.</sub>
