# Undercut

RAG precedent finder over FIA Formula 1 documents. Answers "find incidents like X; what
penalties were given; was it consistent?" with exact FIA document numbers and rule articles.
Open, non-commercial project meant for public use. No F1 logos.

## Naming
- Repo and Python package: `undercut`. Keep "F1"/"Formula 1" out of the project *name*
  (trademarks); fine in descriptions.

## Layout
- `backend/` — all Python work (uv project, Python 3.12 pinned). Package in `backend/src/undercut/`.
- `web/` — Next.js 16 front end (TypeScript, App Router). Tailwind v4 (via `@tailwindcss/turbopack`) +
  shadcn/ui (`components/ui/`, `components.json`), themed in `app/globals.css` by mapping shadcn's token
  names onto our colours (`@theme inline`); chart and replay styles stay plain CSS there. Look: a dark-only
  "race control at night" timing screen (the comment at the top of `globals.css`): Barlow Condensed italic
  for display, JetBrains Mono for labels, refs and numbers, Inter for reading; signal red for the action,
  flag yellow for race control, a kerb stripe (`.kerb`), start lights while waiting. Generic motorsport
  language only, no F1 marks. `web/DESIGN.md` is the design guide (colours, type, answer layout rules);
  keep it in step with `globals.css` and the components.
  Data: Axios client in `lib/api.ts` (calls the API straight from the browser, not through a Next proxy,
  so the API's per-IP rate limit sees real client IPs; the API allows its origin via `CORS_ORIGINS`),
  React Query hooks in `hooks/` (`use-ask.ts` mutation, `use-by-ref.ts` for `/replay` and
  `/race-positions`). Every API response is parsed with zod (`lib/schemas.ts`: schemas, types inferred
  from them; keep in sync with `undercut/server/schemas.py`), and so is the question (3–500 chars). `lib/`
  imports each other relatively with `.ts` so `node --test` can load them (no path aliases there). Components in `components/`; `app/page.tsx` is
  a server component around the client `ask-panel.tsx`. **File names are kebab-case** (`answer-card.tsx`,
  not `AnswerCard.tsx`). Add shadcn components with `npx shadcn@latest add <name>`.
  `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`) is baked in at build time.
  Share links are `/?q=<question>`: the page asks it on load (served from the answer cache when warm) and
  `app/og/route.tsx` draws its link-preview image; `NEXT_PUBLIC_SITE_URL` (default `http://localhost:3000`)
  makes those image URLs absolute. The first cited decision with a replay is shown open above the answer.
  Analytics: PostHog, initialised in `instrumentation-client.ts`; components call only `track` / `trackError`
  from `lib/analytics.ts` (never `posthog-js` directly), so a provider switch touches those two files.
  `lib/cite.ts` splits `[ref]` citations the same way as `answer.inline_refs`. Checks (from `web/`):
  `npm run lint`, `npx tsc --noEmit`, `npm test` (`lib/*.test.mjs`), `npm run build`. Read `web/AGENTS.md`
  first: this Next.js version differs from older docs (bundled docs in `node_modules/next/dist/docs/`).
- Deploy: `backend/Dockerfile` + `compose.prod.yaml` (api, postgres, redis; no published ports) on the VPS (`ssh hushmark`,
  `~/undercut`, rsynced, not a git clone; `.env` there has `POSTGRES_PASSWORD`, `OPENAI_API_KEY`, `CORS_ORIGINS`, `ASK_DAILY_SPEND_CAP_USD=4`; compose passes
  only the variables it lists).
  HTTPS via the shared Caddy in `~/proxy` (serves every app on the VPS over the external `web` network; the API's
  alias there is `undercut-api`) at `undercut-api.nilanjan.xyz`. Update with `./deploy.sh` (code: rsync, rebuild,
  health check); `./deploy.sh --data` also replaces the server's database with the local one (one transaction) and
  clears the answer cache: run it after the post-race scrape / ingest / embed / extract / fetch-replays.
- `docs/` — `api/` (HTTP API reference, one page per endpoint; keep in sync with `undercut/server/`),
  `parser-choice.md`.
- `docker-compose.yml` (repo root) — `pgvector/pgvector:pg17` + `redis:7`. `.env` at repo root
  is read by both compose and the app. Local Redis is on 6380 (6379 is taken by another project).
- `backend/data/raw/` (gitignored): `regulations/2026/`, `guidelines/`, `decisions/<season>/<event>/`
  plus `decisions/manifest.jsonl`. Originals of regs/guidelines live in
  `~/Documents/f1-project-data`. `decisions/` holds decisions only (plus 2 Miami Technical
  Delegate reports kept so the scraper doesn't refetch them); the non-decision PDFs from an
  old `--all` run were moved to `~/Documents/f1-project-data/decisions-extra/` with their
  manifest lines. Ingest opens every file in the manifest, so remove a file and its line together.

## Stack
- FastAPI, SQLAlchemy 2.0 + Alembic (`backend/migrations`), Postgres + pgvector, Postgres FTS
  (generated `tsv` columns + GIN), Redis (caching / jobs later).
- LangChain for LLM structured output, later LangGraph. **Hand-written, not
  delegated to LangChain** (so the core logic stays transparent and testable): article
  chunker, decisions schema + SQL, keyword/vector/hybrid search, eval harness.
- Schema lives in `backend/src/undercut/models.py`; migrations mirror it. **Queries use SQLAlchemy
  (`select()`, `update()`, ORM bulk update by id) over the models, not raw SQL**, so pyright checks
  column names. The only raw `text()` SQL is the two ranking queries in `search.py` (FTS, pgvector,
  UNION), kept as SQL for readability with a comment saying so; follow that pattern only when
  Postgres features make the ORM version unreadable. `embedding` columns are
  `vector(384)` (`EMBEDDING_DIM`) with cosine HNSW indexes; a new model with another dimension
  needs a migration and a full re-embed. Alembic misses vector-dimension and generated-column
  (`tsv`) changes: write those migrations by hand (drop and re-add `tsv` and its index).

## Search and eval (`search.py`, `embeddings.py`, `evals.py`)
- Embeddings: OpenAI only (`text-embedding-3-small`), needs `OPENAI_API_KEY` in `.env`. Asked
  for 384 dims (`EMBEDDING_DIM`) rather than the native 1536: hybrid scored no worse at 384 and the
  vectors are 4x smaller. Text up to 24,000 chars. Full re-embed ~1 min, ~1 cent. A local model
  (fastembed bge-small) was tried and removed: worse ranking, 512-token limit (commit 865d6d1).
- **Changing the model or dimension: re-embed everything** (`uv run undercut embed --all`, plus a
  migration for a new dimension). Nothing checks that stored vectors match the query model; a
  mismatch gives silently wrong results, not an error.
- Search eval at k=10, 40 questions (doc recall / article recall / MRR): hybrid 0.64 / 0.90 / 0.61.
  (On the first 23: keyword 0.60/0.65 doc recall/MRR, hybrid ~0.67/0.72–0.76.)
  OpenAI vectors differ very slightly between calls, so a re-embed alone moves MRR by ~±0.04:
  don't read small differences as real.
- `search(question, k, mode)`: `keyword` (FTS, question words OR-ed, exact boost for article
  IDs found in the question), `vector` (cosine), `hybrid` (default; reciprocal rank fusion of
  the top 50 of each). Refs: decisions `2026/Las Vegas Grand Prix/64`, articles `B5.13.2`,
  guidelines `PG.85` / `DSG.A`.
- Decisions' `tsv` covers title, event, driver, team (weight A), decision (A), reasons (B).
- Both tables have a generated `ref` column: decisions `2026/Las Vegas Grand Prix/64` (unique),
  regulation chunks `B1.6.3a` / `PG.42` / `DSG.L` (one per issue). Query by `ref`; never rebuild it
  from season/event/doc_number or section/article.
- Golden set: `backend/evals/golden-set.jsonl`, one JSON object per line (id, question, type,
  expected_docs, expected_articles, answer_points, notes). The user verifies questions by hand.
  41 since Dec 4 (`drv-001`, a driver's whole season); scores quoted below are on the first 40.
- `uv run undercut eval [--mode keyword|vector|hybrid] [--k 10]`: doc recall@k, article
  recall@k (lenient: any hit citing the article counts) and MRR. Answer quality is not scored
  yet. Re-run after any search, parsing or index change and quote the numbers.

## Checks (run from `backend/`; all must pass before committing)
- `uv run ruff check src tests` and `uv run ruff format src tests`. Line length 112; tests are
  exempt from E501 (fixture HTML/text lines); `Depends`/`typer.Option` defaults allowed (B008).
- `uv run pyright` — **strict mode**, same engine as the editor's Pylance. Must report 0 errors.
- `uv run pytest -q -p no:warnings` — real-PDF tests skip when `backend/data/raw` is missing.
- `uv run alembic check` after model changes (no drift between models and migrations).

## Typing rules (pyright strict)
- pymupdf, pdfplumber, pymupdf4llm and redis have incomplete types (the `openai` SDK is typed).
  Only `parsing/pdf.py` (PDF libs) and `db.py` (`redis_ping`, cache/counter helpers) touch them, reading through `Any`
  and returning our own types (`PdfLine`, `PdfSpan`, `Word`, `Stroke`, `TableBox`). Never
  import pymupdf/pdfplumber elsewhere; use `Document`/`Page` aliases from `parsing.pdf`.
- Give every empty container a type: `rows: list[ChangeRow] = []`,
  `field(default_factory=list[Line])`. No bare `dict`/`list` in annotations.
- BeautifulSoup attributes can be lists: use `_attr()` / `get_attribute_list()`.
- `reportMissingTypeStubs = false` is the only relaxed rule. Don't add `# type: ignore`.

## Data sources (V1 = 2026 season)
- Stewards' decisions from fia.com/documents/champions/formula-1 (see `decisions/scraper.py`
  docstring for the site structure). Filter to the F1 championship (F2/F3 are mixed in).
- `From: The Stewards` alone is NOT a decision filter: classifications, grids, entry list,
  timetable and championship points are also "From The Stewards". Header text uses `\xa0`.
- 2026 regulations Sections A–F. One issue per section on disk so far. Each issue marks
  changes vs the previous issue in **pink text** (`#ff00ff`); green = non-binding comments,
  red = governance, orange = document references.
- Driving Standards Guidelines and Penalty Guidelines: `doc_type='guideline'` (no regulatory value).
  Penalty Guidelines is a table → one chunk per offence row.
- Race laps from Jolpica (`api.jolpi.ca/ergast`, free, Ergast-compatible; ~500 requests/hour):
  `uv run undercut fetch-laps` after each race stores every finished race's lap-by-lap positions in
  `race_laps` (`laps.py`), ~15 requests a race; `--refetch` redoes stored races. Jolpica race names
  that differ from the FIA's go in `laps.EVENT_NAMES` (a mismatch logs a warning). Served by
  `GET /race-positions?ref=` for race decisions only; its incident lap is the replay's lap, else a lap
  the decision states ("on Lap 33").
- Incident replays from OpenF1 (`api.openf1.org`, free for past sessions, **refuses every request while
  any live session runs**, answers 404 for "no rows"): `uv run undercut fetch-replays [--event]` after a
  race weekend (`replays.py`, ~1 h for a season at 2.5 s a request; re-runs continue). Each session's
  race control "… INCIDENT INVOLVING CAR(S) … NOTED … (hh:mm:ss)" and "… DELETED - TRACK LIMITS AT TURN n
  LAP n hh:mm:ss" messages are matched to decisions (same session, decision's car, within 10 min of its
  incident Time, then title words, cars, turn, kind, time); 10 s before to 6 s after of positions and car
  data per named car go in `replays` (JSONB), one lap per event in `track_outlines`. Many noted messages
  (most up to Canada, a few later) have no `(hh:mm:ss)`: matched by when they were posted, then the whole decision minute
  is fetched and zero is the two cars' closest point (`timing` `closest_approach`) or the minute's
  middle for one car (`minute`). A deleted lap only matches a track-limits decision. Served by
  `GET /replay?ref=`. Unmatched by design: multi-car tables, automatic speeding fines. Practice starts on
  reconnaissance laps are in the Race/Sprint session's messages (`replays.SESSION_NAMES`).
  `ingest-decisions` cascades to `replays`: run `fetch-replays` again after it.
- Decisions have two `**Time**` fields: the header's (document issued) comes first in most, the
  incident's (local, to the minute) in the "No / Driver … Session" block after it. Use the last one.
- FastF1 3.10 needs an F1 TV login for any timing data (F1's feed returns 401 without one); not used.
  Later: International Court of Appeal decisions.

## Parsing (see docs/parser-choice.md)
- All PDFs are text-based; OCR off everywhere. Always parse via `undercut.parsing.pdf`
  (`to_markdown` forces `use_ocr=False`; pymupdf4llm defaults to OCR on). No Docling.
- Regulations: pymupdf **spans**, not Markdown (`regulations/extract.py` → `splitter.py`).
  Furniture dropped by position (y < 40 / y > 775pt); article IDs = bold spans at x ≈ 43pt
  (contents pages list them non-bold); body at x ≈ 92pt, items `a.` at 92pt, continuations
  at 113pt; paragraphs are 21.5pt apart vs 15.5pt line spacing. Colour: pink = changed,
  red/orange/green = annotations (dropped), white = hidden. IDs can be split over spans
  (`C15.1` + `.1`). Stop at the "APPROVED CHANGES … SUBSEQUENT YEARS" appendix (2027+ text).
  Deleted wording = pink + strikethrough (thin line through mid-glyph) → removed from text,
  kept as `deleted`. A struck ID = deleted article (e.g. old B1.5.11 "Rain Hazard" in B Iss 09,
  replaced by a new B1.5.11 under the same number).
- Article IDs: no letter-suffixed headings exist in 2026; `B1.6.3a` / `B1.6.3(a)(i)` /
  `B 5.13.2` in decisions are lettered items or spacing variants → normalise citations.
- Decisions (`decisions/header.py`, `decisions/pipeline.py`): header and body fields from
  plain text (label line, then value lines; `\xa0` normalised). `full_text` from pymupdf4llm.
  A decision = from The Stewards AND (a `Decision` field OR title starting Infringement /
  Decision / Offence). Summonses and timing sheets are skipped. Citations normalised:
  `B 5.13.2`→`B5.13.2`, `B1.6.3(a)(i)`→`B1.6.3a`, Appendix L → `ISC App L Ch IV 2d`
  (same form as the Penalty Guidelines), Code articles → `ISC 12.4.1e`.
  `driver`, `car_number`, `team` come from the "No / Driver" and "Competitor" lines (single-
  driver decisions only; in multi-driver tables "Competitor" heads the table, so they stay NULL).
  `uv run undercut ingest-decisions` replaces rows by source URL, which wipes embeddings,
  extractions and replays for those rows; then run `uv run undercut embed`, `uv run undercut extract`
  and `uv run undercut fetch-replays` (each only processes rows still missing).

## LLM extraction (`decisions/extract.py`)
- OpenAI `gpt-5.4-mini` via LangChain structured output fills `offence_type`, `penalty_type`,
  `penalty_value` (free text, e.g. "team fined €30,000 (€20,000 suspended)"), `penalty_points`,
  `outcome` for decisions with `outcome` NULL. Categories are the `Literal` types in that file
  (24 offence types + `other`, 12 penalty types, 4 outcomes); the prompt's rules decide edge
  cases (practice starts → `start_procedure`; pit-lane start → `parc_ferme`; SC/VSC slow driving
  → `safety_car_vsc`). Change a category = update the Literal, the prompt and the labels together.
- One primary offence per decision; all cited articles stay in `articles_cited`.
- `apply_title_rules` overrides the model where the prompt wasn't enough: a title containing
  "practice start" is always `start_procedure` (the text cites Race Director instructions).
- `uv run undercut eval-extraction` re-extracts the 32 hand labels in
  `backend/evals/extraction-labels.jsonl` and scores each field (`penalty_value` is checked by eye).
  Last run: 31/32 rows exact. The model varies slightly between runs on borderline cases (formal
  warning vs reprimand, Russell's Canada "Unsafe act" vs misconduct): ~1 in 30 flips per run.
- After changing the prompt or categories, clear the five columns and re-extract all decisions
  (~12 min, cents) so every row follows the same rules.
- LangChain's `with_structured_output` is partially typed: read it through `Any` and
  `isinstance`-check the result (`extract.py`, `answer.py`, `evals.grade_points`).

## API (`undercut/server/`, run with `uv run undercut serve`)
- **API docs live in `docs/api/`, and every API change updates them in the same change**: a new or
  changed endpoint, field, error, limit or API setting. Layout (matches the wisp project):
  - `docs/api/README.md`: index. "In plain words" summary, metadata table (last updated, scope,
    version), endpoints table linking each page, then shared sections: identity/availability,
    document refs, request/response conventions, shared errors, known discrepancies, data and
    privacy, suggested client workflow, evidence (links to code and tests), changelog.
  - `docs/api/<resource>/<action>.md` per endpoint (`health/get-health.md`, `search/search-documents.md`,
    `ask/ask-question.md`): plain words, metadata, endpoint-and-access table, parameters/body table,
    success response field table (type, nullable, meaning) with a real example, error table
    (status, body, when, client action), backend workflow, client notes, edge cases and
    limitations, related endpoints and evidence, changelog.
  - Examples come from real responses, never invented; check error shapes against the running app.
    Bump "Last updated" and add a changelog row on every page you touch; add new pages to the
    index table. Verify relative links resolve. FastAPI's `/docs` is generated; `docs/api/` is
    the human-written contract.
- `GET /health`, `GET /search?q=&k=&mode=` (hits only), `POST /ask {"question"}` → answer,
  `cited_decisions` (ref, title, FIA PDF url), `cited_articles`, `cached`.
- `/ask` answers are cached in Redis for a day (`ask:v1:<sha256 of the lower-cased question>`) and
  limited per client IP by a token bucket (`db.take_token`, one Lua script in Redis): `ASK_BURST` (5) uncached
  questions at once, refilled at `ASK_LIMIT_PER_HOUR` (30, one every 2 min); 429 when empty.
  `server/spend_cap.py`: the model cost of each uncached answer (LangChain usage metadata priced with
  `answer.PRICES`) adds to `ask-spend:<UTC date>` in Redis; at `ASK_DAILY_SPEND_CAP_USD` ($2) /ask
  returns 503 until midnight UTC. Redis down: cache and rate limit fail open, the spend cap fails closed
  (503). A new answer model needs its price in `answer.PRICES` (unknown models are charged the dearest).
- **After re-ingest, re-embed or re-extract, clear the answer cache**, or old answers are served
  for up to a day: `docker exec undercut-redis-1 redis-cli --scan --pattern 'ask:*' | xargs -r
  docker exec -i undercut-redis-1 redis-cli del` (or bump `v1` in `_cache_key`).
- Redis is only touched through the typed helpers in `db.py` (`cache_get`, `cache_set`, `take_token`, `add_amount`).
- Layout: `server/main.py` creates the app and includes one router per resource from `server/routes/`
  (`health.py`, `search.py`, `ask.py`, `race_positions.py`, `replay.py`); request/response models in `server/schemas.py`; Redis-backed `server/answer_cache.py`,
  `server/rate_limit.py` and `server/spend_cap.py`. Routes only translate HTTP to `undercut.search` /
  `undercut.answer` calls; logic stays out of them. A new endpoint = a new router module (or a
  route in the matching one), its models in `schemas.py`, a test, and its `docs/api/` page.
- API tests (`tests/test_api.py`) replace Redis (`db.cache_get/cache_set/take_token/add_amount`; `tests/test_rate_limit.py` runs the
  bucket script against the local Redis) and the model
  (`answer.ask`) with fakes. `answer.ask` returns cited decisions with title and FIA URL already
  looked up, so routes need no database access. Modules call these through
  their module (`db.x`, `answer.ask`) so tests can patch them in one place.

## Answers (`answer.py`)
- `uv run undercut ask "question"`: first a small call maps the question to `Scope` (offence
  types from the extraction categories, events, drivers); for questions across decisions every matching
  decision comes from SQL as a MATCHING DECISIONS table (max 60 rows). Drivers come from the `driver` column,
  so a driver's decisions inside multi-driver tables (181 of 523 rows have no driver) are missed. Before
  drivers were added, "all Hamilton penalties" got no table and listed 9 of his 13 from search alone. Then hybrid search (top 12) → context blocks (decisions with
  driver, session, extracted offence/penalty/points/outcome, cited articles, decision and first
  1,500 chars of reasons; regulation/guideline chunks with text) → OpenAI `ANSWER_MODEL` (default `gpt-5.4`)
  structured output: answer with inline `[ref]` citations + `cited_docs` + `cited_articles` (refs cited
  inline but missing from the lists are added, `inline_refs`).
- Article citations are normalised with `citations()` ("B5.13.2(b)" → "B5.13.2b"); a lettered
  item counts when its article is in the context. Citations not in the context (retrieved refs,
  articles retrieved decisions cite, table rows) are dropped and logged.
- Models: `ANSWER_MODEL` (default `gpt-5.4` since Dec 4; was `gpt-5.4-mini`) and `ANSWER_REASONING_EFFORT` (default unset = the
  model's default) in `.env` or the environment choose the model for the final answer call only
  (`answer_llm()`); the scope step stays on `answer.MODEL` (mini). `GRADER_MODEL` (default `gpt-5.4-mini`) is
  the eval grader and claims checker. Clear the answer cache after changing `ANSWER_*`.
  Subset comparison (Dec 4; `--only precedent --only consistency`, 9 questions, 2 runs each, grader mini,
  no claims): cited docs / cited articles / answer points / s per answer / $ per run:
  mini 0.84 / 0.92 / 0.70 (0.83 and 0.57) / 5.4 / $0.06; gpt-5.4 0.97 / 0.94 / 0.89 / 12 / $0.22;
  gpt-5.5 0.96 / 0.94 / 0.95 / 19 / $0.60. mini's misses are mostly dropped rows in consistency answers.
  Full 40 with `--claims`, gpt-5.4 (2 runs): 0.98 / 0.92 / 0.83-0.84, claims 14 in 12 and 8 in 7, 7.5 s,
  $0.96 per run (~2 cents per /ask). vs mini 0.90 / 0.93 / 0.79, 8-11 flags: better doc recall, points
  within grader noise, same count/"only" errors. Both runs said `B10.1.1a` (a real item: press
  conferences) applies to all the media decisions, but Russell's Mexico case is post-race media, `B10.1.4e`:
  a lumping error like the counts, not a citation-filter bug.
- **Evals cost money: say the cost before running one.** A full `eval-answers` run (40 questions, with
  `--claims`) is ~160 calls, ~$1 with gpt-5.4 answers (Dec 4); gpt-5.5 answers cost ~3x more. While
  iterating use a subset: `--only <id or type>` (repeatable, e.g. `--only precedent --only consistency`,
  9 questions). The run prints tokens and an upper-bound $ per model (`evals.PRICES`; add a model's price
  there or it shows "price unknown").
- `uv run undercut eval-answers [--only ...] [--claims]`: per golden question, cited-doc recall and
  cited-article recall against `expected_docs` / `expected_articles`, and an LLM grader marks each
  `answer_points` item covered or not. Missed points are printed for review. With `--claims` a second call
  (`unsupported_claims`) splits each answer into claims and checks them against the context the model
  was given (`Result.context`): verdicts supported / judgment / unsupported / contradicted; the last two
  are printed and counted ("unsupported claims N in M/40 answers"). Without the "judgment" verdict the
  checker flagged summaries and refusals (92 flags); with it, 8 in 5/40 (Dec 1), mostly real (wrong
  counts, "only" when the table has more, a TTCS rule applied to the race). It still sometimes flags a
  correct out-of-scope refusal. Flags move between runs (8 in 5, then 11 in 9 twice): compare totals over
  two runs, not single flags. The most common real error is a wrong count or "only"/"all" over the
  MATCHING DECISIONS table. Tried Dec 1, no change over two runs each, both removed: a prompt rule to
  check every row before counting (11/9, 11/9), and a computed COUNTS block (by outcome and penalty
  type, with refs) under the table (10/9, 11/9). The errors are mostly the model choosing a subset
  ("only X fits dawdling", "race cases were all 5 s") or adding numbers itself, not counting rows.
  `GLOSSARY` (LTCS/TTCS, which the chunks use but never define) goes to both the answer prompt and the
  checker.
  The prompt tells the model the reader never sees the documents (Dec 4: answers had said "Using the
  MATCHING DECISIONS table…"). Subset after (`--only precedent --only consistency`, gpt-5.4, 1 run):
  0.99 / 0.94 / 0.96, no answer mentioned the table, context or "documents provided".
  Search-only baseline: cited-doc recall 0.66, cited-article recall 0.68, answer points 0.57.
  With the scope + matching table: 0.92 / 0.64 / 0.85 on 23 questions; 0.92 / 0.52 / 0.80 on 40
  (re-run Nov 30: 0.93 / 0.65 / 0.78). Article fix (Nov 30: table rows list each decision's articles,
  the prompt asks for the decided-under article with every decision, inline `[refs]` in the answer
  text are merged into the cited lists): 0.92 / 0.93 / 0.74 and 0.88 / 0.95 / 0.76 on two runs.
  Remaining misses: rule details not restated, "guidelines, not regulations" rarely said, the grader
  sometimes fails correct refusals. Out-of-scope questions (2025,
  events not scraped) are refused correctly.
- The grader was spot-checked on 11 answers (Nov 2026): ~3 of ~33 point verdicts wrong, in both
  directions (one false miss, two lenient passes), so scores are roughly unbiased, ±~0.05. It only
  checks coverage of the expected points; wrong or invented statements are the claims check's job.
- Guidelines (`regulations/guidelines.py`): Driving Standards (section `DSG`) split on
  lettered headings A–L at x ≈ 54pt. Penalty Guidelines (section `PG`) from pdfplumber
  *words* (ruling lines are unreliable): fixed column x-ranges, new offence when the Offence
  column gap > 14pt, other words join the vertically nearest offence; categories are bold
  rows centred at x ≈ 425pt. Articles `PG.<n>`.
- `uv run undercut ingest-regs` loads everything; replaces rows per (doc_type, section, issue);
  then `uv run undercut embed`.

## Scraper rules
- ~1 s between requests, clear User-Agent with no personal details, skip URLs in the manifest.
- fia.com rate-limits downloads: ~100–120 files, then HTTP 429 (no Retry-After) for ~45 min.
  The scraper waits 60 s on a 429, skips a file after 3 tries (next run retries it), and by
  default downloads only Infringement / Decision / Offence titles (`--all` for everything).
  For a full season use `SCRAPER_DELAY_SECONDS=3`.
- Run by hand after each race (`uv run undercut scrape`). Scheduling comes in 2027.
