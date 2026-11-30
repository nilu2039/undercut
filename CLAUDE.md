# Undercut

RAG precedent finder over FIA Formula 1 documents. Answers "find incidents like X; what
penalties were given; was it consistent?" with exact FIA document numbers and rule articles.
Open, non-commercial project meant for public use. No F1 logos.

## Naming
- Repo and Python package: `undercut`. Keep "F1"/"Formula 1" out of the project *name*
  (trademarks); fine in descriptions.

## Layout
- `api/` — all Python work (uv project, Python 3.12 pinned). Package in `api/src/undercut/`.
- `web/` — front end, later. Leave it alone for now.
- `docker-compose.yml` (repo root) — `pgvector/pgvector:pg17` + `redis:7`. `.env` at repo root
  is read by both compose and the app. Local Redis is on 6380 (6379 is taken by another project).
- `api/data/raw/` (gitignored): `regulations/2026/`, `guidelines/`, `decisions/<season>/<event>/`
  plus `decisions/manifest.jsonl`. Originals of regs/guidelines live in
  `~/Documents/f1-project-data`.

## Stack
- FastAPI, SQLAlchemy 2.0 + Alembic (`api/migrations`), Postgres + pgvector, Postgres FTS
  (generated `tsv` columns + GIN), Redis (caching / jobs later).
- LangChain for LLM structured output, later LangGraph. **Hand-written, not
  delegated to LangChain** (so the core logic stays transparent and testable): article chunker, decisions schema + SQL, keyword search, eval harness.
- Schema lives in `api/src/undercut/models.py`; migrations mirror it. `embedding` columns
  have no fixed dimension until the embedding model is chosen.

## Checks (run from `api/`; all must pass before committing)
- `uv run ruff check src tests` and `uv run ruff format src tests`. Line length 112; tests are
  exempt from E501 (fixture HTML/text lines); `Depends`/`typer.Option` defaults allowed (B008).
- `uv run pyright` — **strict mode**, same engine as the editor's Pylance. Must report 0 errors.
- `uv run pytest -q -p no:warnings` — real-PDF tests skip when `api/data/raw` is missing.
- `uv run alembic check` after model changes (no drift between models and migrations).

## Typing rules (pyright strict)
- pymupdf, pdfplumber, pymupdf4llm and redis have incomplete types. Only
  `parsing/pdf.py` (PDF libs) and `db.py` (`redis_ping`) touch them, reading through `Any`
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
- Later: International Court of Appeal decisions, FastF1 (via `fastf1.ergast`). No OpenF1 in V1.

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
  `uv run undercut ingest-decisions` replaces rows by source URL. LLM extraction (driver,
  offence, penalty, outcome) is a later session.
- Guidelines (`regulations/guidelines.py`): Driving Standards (section `DSG`) split on
  lettered headings A–L at x ≈ 54pt. Penalty Guidelines (section `PG`) from pdfplumber
  *words* (ruling lines are unreliable): fixed column x-ranges, new offence when the Offence
  column gap > 14pt, other words join the vertically nearest offence; categories are bold
  rows centred at x ≈ 425pt. Articles `PG.<n>`.
- `uv run undercut ingest-regs` loads everything; replaces rows per (doc_type, section, issue).

## Scraper rules
- ~1 s between requests, clear User-Agent with no personal details, skip URLs in the manifest.
- fia.com rate-limits downloads: ~100–120 files, then HTTP 429 (no Retry-After) for ~45 min.
  The scraper waits 60 s on a 429, skips a file after 3 tries (next run retries it), and by
  default downloads only Infringement / Decision / Offence titles (`--all` for everything).
  For a full season use `SCRAPER_DELAY_SECONDS=3`.
- Run by hand after each race (`uv run undercut scrape`). Scheduling comes in 2027.
