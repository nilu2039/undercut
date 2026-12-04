# GET /health

**In plain words:** Check whether Undercut can reach its database and its cache right now.
A success means Postgres answered a small query and Redis answered a ping.

| Metadata | Value |
| --- | --- |
| Last updated | 2026-12-04 |
| Availability | All environments |

## Endpoint and access

| Property | Value |
| --- | --- |
| Method | `GET` (no `HEAD`: returns `405`) |
| URL | `/health` |
| Authentication | None |
| Parameters/body | None; query parameters are ignored |
| Persistent side effects | None |
| OpenAI calls | None |

```sh
curl -i http://127.0.0.1:8000/health
```

## Success response — 200 OK

| Field | Type | Nullable | Meaning |
| --- | --- | --- | --- |
| `status` | string | No | Exactly `ok`. |
| `postgres` | string | No | Exactly `ok`: `select 1` succeeded. |
| `redis` | string | No | Exactly `ok`: Redis answered `PING`. |

```json
{
  "status": "ok",
  "postgres": "ok",
  "redis": "ok"
}
```

## Failure response — 500 Internal Server Error

When Postgres or Redis cannot be reached, the probe raises and the response is the plain-text
body `Internal Server Error` (`text/plain`). It does not say which dependency failed. See
[shared errors](../README.md#shared-errors).

## Backend workflow

1. Open a database session and run `select 1`.
2. Ping Redis at `REDIS_URL`.
3. Return the success body. Any exception in either step becomes a 500.

Each call probes again; nothing is cached, so a later call returns 200 after recovery.

## Client integration notes

Use the HTTP status as the signal. Repeated calls are safe. The server defines no polling
interval or `Retry-After`.

## Edge cases and limitations

- The probe does not check that migrations are applied, that documents are loaded, that
  embeddings or extractions exist, or that `OPENAI_API_KEY` works. A 200 does not guarantee
  `/ask` can answer.
- A Redis outage fails this probe. [/search](../search/search-documents.md) keeps working without
  Redis; [/ask](../ask/ask-question.md) refuses new questions (503). See
  [known discrepancies](../README.md#known-discrepancies).
- Failure is 500, not 503.

## Related endpoints and evidence

- [Ask](../ask/ask-question.md) exercises the full pipeline, including OpenAI.
- Implementation: [health route](../../../backend/src/undercut/server/routes/health.py),
  [database helpers](../../../backend/src/undercut/db.py).

## Changelog

| Date | Change |
| --- | --- |
| 2026-12-04 | Evidence links point to `backend/` (folder renamed from `api/`). |
| 2026-12-04 | A Redis outage now stops `/ask` too. |
| 2026-11-30 | Documented the health probe, its failure shape and limitations. |
