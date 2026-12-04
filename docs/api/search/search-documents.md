# GET /search

**In plain words:** Find the documents most relevant to a query: stewards' decisions,
regulation articles and guideline rows, best first. No answer is written; use this to show
sources or to explore.

| Metadata | Value |
| --- | --- |
| Last updated | 2026-12-04 |
| Availability | All environments |

## Endpoint and access

| Property | Value |
| --- | --- |
| Method | `GET` (no `HEAD`: returns `405`) |
| URL | `/search` |
| Authentication | None |
| Persistent side effects | None |
| OpenAI calls | 1 embedding of `q` in `vector` and `hybrid` mode; none in `keyword` mode |
| Caching / rate limit | None |

## Query parameters

| Name | Type | Required | Default | Rules and meaning |
| --- | --- | --- | --- | --- |
| `q` | string | Yes | — | 3–500 characters. Plain language, names, events or article IDs (`B5.13.2`, `App L Ch IV 2d`). |
| `k` | integer | No | `10` | 1–50: how many results to return. |
| `mode` | string | No | `hybrid` | `keyword` (Postgres full-text search), `vector` (embedding similarity) or `hybrid` (both, fused). |

Other query parameters are ignored.

```sh
curl 'http://127.0.0.1:8000/search?q=unsafe%20release%20fine&k=3'
```

## Success response — 200 OK

A JSON array of hits, best first, at most `k` long. Decisions, regulation chunks and guideline
rows are mixed in one ranking.

| Field | Type | Nullable | Meaning |
| --- | --- | --- | --- |
| `[].kind` | string | No | `decision`, `regulation` or `guideline`. |
| `[].ref` | string | No | [Document ref](../README.md#document-refs). |
| `[].title` | string | Yes | Decision title, or the article's heading path (`Pit Lane Speed limits › …`). |
| `[].score` | number | No | Ranking score; its scale depends on `mode` (below). Only compare scores within one response. |
| `[].articles` | string array | No | For decisions: the articles the decision cites. For regulation and guideline hits: their own ref. |

Real response for the example above (first hit shown):

```json
[
  {
    "kind": "decision",
    "ref": "2026/Bahrain Grand Prix/58",
    "title": "Infringement - Car 27 - Unsafe release",
    "score": 0.031544957774465976,
    "articles": ["B1.6.2", "ISC 12.2.1h"]
  }
]
```

An empty array means nothing matched (possible in `keyword` mode for unusual wording).

## Error responses

| HTTP status | Body | When | Client action |
| --- | --- | --- | --- |
| 422 | [Validation error](../README.md#shared-errors), `loc: ["query", "q"]` | `q` missing, shorter than 3 or longer than 500 characters. | Fix the query. |
| 422 | Validation error, `loc: ["query", "k"]` | `k` below 1, above 50 or not an integer. | Use 1–50. |
| 422 | Validation error, `loc: ["query", "mode"]` | `mode` is not `keyword`, `vector` or `hybrid`. | Use a listed mode. |
| 500 | Plain text `Internal Server Error` | Database unreachable, or OpenAI failed in `vector`/`hybrid` mode (for example no `OPENAI_API_KEY`). | Retry later, or use `mode=keyword`, which needs no OpenAI call. |

## Backend workflow

- **`keyword`:** the query's words are combined with OR (Postgres would otherwise require all
  of them) and ranked with `ts_rank` over each document's search index. Decisions index title,
  event, driver and team at the highest weight, then the decision text and reasons; regulation
  chunks index article ID and heading, then text. Article IDs found in `q` get an exact-match
  boost of `+1.0`, so a document citing or being `B5.13.2` ranks first. Score: `ts_rank`, plus 1
  on an ID match.
- **`vector`:** `q` is embedded with OpenAI `text-embedding-3-small` (384 dimensions) and
  documents are ranked by cosine similarity. Score: similarity, about 0–1.
- **`hybrid`:** runs both with 50 results each and merges them by reciprocal rank fusion
  (each list contributes `1 / (60 + rank)`), so documents ranked well by both rise. Score: the
  fused value, typically 0.01–0.04.

## Client integration notes

- Prefer `hybrid` (the default): keyword search handles names and article IDs, vector search
  handles paraphrases ("dawdling behind the safety car"), and fusion keeps both.
- Use `mode=keyword` when OpenAI is unavailable or for free, deterministic results.
- Link decision hits to their PDFs through [/ask](../ask/ask-question.md) citations; search
  hits do not include the FIA URL.

## Edge cases and limitations

- Results can include several issues of the same regulation article if more than one issue is
  loaded; today one issue per section is loaded.
- Only the first 24,000 characters of a document are embedded, so the very end of the longest
  appendices is found by keyword search only.
- OpenAI embeddings vary very slightly between calls, so `vector`/`hybrid` orderings of
  near-equal documents can differ between identical requests.

## Related endpoints and evidence

- [Ask](../ask/ask-question.md) uses this search (`hybrid`, top 12) as one of its inputs.
- Implementation: [search route](../../../backend/src/undercut/server/routes/search.py),
  [search](../../../backend/src/undercut/search.py), [embeddings](../../../backend/src/undercut/embeddings.py).
- Verification: [API tests](../../../backend/tests/test_api.py), [fusion tests](../../../backend/tests/test_search.py);
  retrieval quality is measured by `uv run undercut eval` (40 golden questions).

## Changelog

| Date | Change |
| --- | --- |
| 2026-12-04 | Evidence links point to `backend/` (folder renamed from `api/`). |
| 2026-11-30 | Documented keyword, vector and hybrid search, scores and validation. |
