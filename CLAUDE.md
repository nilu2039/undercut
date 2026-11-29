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
- Regulations: pymupdf4llm → Markdown → strip page headers/footers (regex) → own regex article
  splitter. Articles appear as list items (`- **B1.3.1** …`), list items `a.`/`b.` nested below.
  Real letter-suffixed headings are rare (`C7.4.1b`); stewards' citations like `B1.6.3a` /
  `B1.6.3(a)(i)` / `B 5.13.2` refer to list items inside an article and need normalising.
  Pink change marks come from pymupdf text spans (no Markdown keeps colour).
- Decisions: header fields by regex on `pymupdf.get_text()` page 1 (label line, value line);
  body from pymupdf4llm. LLM extraction (driver, offence, penalty) is a later session.
- Penalty Guidelines: pdfplumber `extract_tables()` (8 columns kept); merge wrapped lines into
  one row per offence. pymupdf4llm loses columns on some pages.

## Scraper rules
- ~1 s between requests, clear User-Agent with no personal details, skip URLs in the manifest.
- Run by hand after each race (`uv run undercut scrape`). Scheduling comes in 2027.
