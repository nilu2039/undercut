# POST /ask

**In plain words:** Ask a question about 2026 stewards' decisions or regulations and get a short
written answer. Every fact is cited inline with a decision or article ref, and every cited
decision comes with a link to the FIA PDF.

| Metadata | Value |
| --- | --- |
| Last updated | 2026-12-05 |
| Availability | All environments |

## Endpoint and access

| Property | Value |
| --- | --- |
| Method | `POST` |
| URL | `/ask` |
| Authentication | None |
| Persistent side effects | Stores the response in the Redis answer cache for 24 hours; adds its model cost to today's spend total |
| OpenAI calls | 1 embedding + 2 chat calls per uncached question (scope: `gpt-5.4-mini`; answer: `ANSWER_MODEL`, default `gpt-5.4`, about 2 cents); none when cached |
| Typical latency | 5–15 s uncached (questions across many decisions take longest); milliseconds cached |

## Request body

| Field | Type | Required | Meaning and constraints |
| --- | --- | --- | --- |
| `question` | string | Yes | 3–500 characters. Any wording: names, events, paraphrases ("dawdling behind the safety car"). |

Unknown extra fields are ignored. Send `Content-Type: application/json`.

```sh
curl -X POST http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question": "What penalty did Perez get for hitting car 51 in Las Vegas?"}'
```

## Success response — 200 OK

| Field | Type | Nullable | Meaning |
| --- | --- | --- | --- |
| `question` | string | No | The question as sent (for a cached answer: as first asked). |
| `answer` | string | No | The answer, with inline citations in square brackets: `[2026/Las Vegas Grand Prix/61]`, `[B5.13.2]`. |
| `cited_decisions` | array | No | Decisions cited, in citation order; empty if none. |
| `cited_decisions[].ref` | string | No | [Decision ref](../README.md#document-refs). |
| `cited_decisions[].title` | string | Yes | Decision title; null only if the decision vanished between answering and lookup. |
| `cited_decisions[].url` | string | Yes | The FIA PDF on fia.com; null as above. |
| `cited_articles` | string array | No | Regulation, guideline and ISC refs cited, normalised (`B5.13.2(b)` → `B5.13.2b`). |
| `cached` | boolean | No | `true` when served from the answer cache. |

Real response for the example above:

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

When the documents do not contain the answer (a 2025 race, an event not yet scraped), the answer
says so and cites nothing; this is a 200, not an error.

## Error responses

| HTTP status | Body | When | Client action |
| --- | --- | --- | --- |
| 422 | [Validation error](../README.md#shared-errors), `loc: ["body", "question"]` | `question` missing, shorter than 3 or longer than 500 characters. | Fix the question. |
| 422 | Validation error, `loc: ["body"]` | Missing body, a non-object body, or malformed JSON (`type: "json_invalid"`). | Send `{"question": "…"}` as JSON. |
| 429 | `{"detail": "limit reached: 5 new questions at once, then 30 per hour; try again in a few minutes"}` | This client IP has used its burst of `ASK_BURST` uncached questions and they have not refilled yet (one comes back every 3600 / `ASK_LIMIT_PER_HOUR` seconds, 2 minutes by default). | Wait a few minutes; cached questions still work. |
| 503 | `{"detail": "today's budget for new answers is used up; try again after midnight UTC"}` | Model spend on uncached answers today (all clients together) reached `ASK_DAILY_SPEND_CAP_USD`. | Try again after midnight UTC; cached questions still work. |
| 503 | `{"detail": "new answers are unavailable right now; try again later"}` | Redis is down, so the spend cap can't be checked. | Retry later. |
| 500 | Plain text `Internal Server Error` | OpenAI failed (for example no `OPENAI_API_KEY`), or the database is down. | Retry later. Nothing is cached, but the attempt uses up a rate-limit token and any model calls already made count towards the daily spend. |

## Rate limit, spend cap and caching

- **Cache first:** the question is lower-cased and its whitespace collapsed, then hashed; a
  cached answer for the same text is returned immediately with `cached: true`. Cached answers
  do not count towards the rate limit or the spend cap. Entries live for `ASK_CACHE_TTL_SECONDS` (24 hours).
- **Then the limit:** a token bucket per client IP. Each uncached question takes a token; a
  client starts with `ASK_BURST` (default 5) and gets them back at `ASK_LIMIT_PER_HOUR` (default 30,
  so one every 2 minutes), never holding more than `ASK_BURST`. So 5 questions at once, then about
  30 an hour. The attempt counts even if answering then fails.
- **Then the spend cap:** the model cost of every uncached answer (tokens from the usage OpenAI
  reports, priced per model; a model with no price is charged at the dearest one) is added to a
  total per UTC day, shared by all clients. Once the total reaches `ASK_DAILY_SPEND_CAP_USD`
  (default $2, about 100 questions on `gpt-5.4`) new questions get 503 until midnight UTC.
  Answers already in progress finish, so the total can pass the cap by a few cents. The query
  embedding (a fraction of a cent) is not counted.
- **Redis down:** the cache and rate limit are skipped (logged), but the spend cap can't be checked,
  so the question is refused with 503 and no model is called.

## Backend workflow

1. **Cache, rate limit and spend cap**, as above.
2. **Scope:** a first chat call maps the question to offence categories (24 fixed types such as
   `unsafe_release`, `media_commitments`) and events, when it asks about a kind of offence across
   decisions ("how were unsafe releases punished?"). Event nicknames resolve to stored names
   (Brazil → São Paulo Grand Prix).
3. **Matching decisions:** for a scoped question, every 2026 decision of those offence types
   (and events) is loaded from the database, up to 60, with its extracted penalty, points and
   outcome. This is what makes precedent and consistency answers complete.
4. **Search:** [hybrid search](../search/search-documents.md) adds the top 12 documents for the
   question (rule text, specific incidents).
5. **Answer:** a second chat call writes the answer from those documents only, citing each fact.
6. **Citation check:** article citations are normalised; citations to anything not given to the
   model are dropped and logged, so every returned ref is a real document that was used.
7. **Links:** titles and FIA URLs are looked up for cited decisions; the response is cached and
   the cost of steps 2 and 5 is added to today's spend.

## Client integration notes

- Render `answer` with its `[ref]` markers as links: decision refs to their
  `cited_decisions[].url`, article refs as labels or tooltips.
- Treat answers as a research aid: they summarise FIA documents but can misread them. Show the
  cited sources next to the answer.
- To refresh a cached answer before it expires, change the question text (or clear the cache
  server-side).

## Edge cases and limitations

- Answers cover the 2026 season only, and only events scraped so far.
- Extracted penalty fields come from an LLM and are about 97% accurate on hand-checked labels;
  borderline cases (for example "formal warning" vs "reprimand") can differ.
- Some answers cite the decisions but not the specific article a question is about.
- The model varies slightly between calls; asking the same uncached question twice can produce
  differently worded answers.

## Related endpoints and evidence

- [Search](../search/search-documents.md) shows the ranked documents behind an answer.
- Implementation: [ask route](../../../backend/src/undercut/server/routes/ask.py),
  [answer pipeline](../../../backend/src/undercut/answer.py), [cache](../../../backend/src/undercut/server/answer_cache.py),
  [rate limit](../../../backend/src/undercut/server/rate_limit.py), [spend cap](../../../backend/src/undercut/server/spend_cap.py), [LLM extraction](../../../backend/src/undercut/decisions/extract.py).
- Verification: [API tests](../../../backend/tests/test_api.py), [answer tests](../../../backend/tests/test_answer.py);
  answer quality is measured by `uv run undercut eval-answers` (40 golden questions; last run
  0.80 of expected points covered).

## Changelog

| Date | Change |
| --- | --- |
| 2026-12-05 | Rate limit is now a token bucket: 5 new questions at once (`ASK_BURST`), refilled at 30 an hour; new 429 message. |
| 2026-12-04 | Evidence links point to `backend/` (folder renamed from `api/`). |
| 2026-12-04 | Daily spend cap (503 when reached); Redis down now refuses new questions instead of answering without limits. |
| 2026-12-04 | Answers now come from `gpt-5.4` (setting `ANSWER_MODEL`); latency and cost updated. |
| 2026-11-30 | Documented ask, its caching and rate limit, the answer pipeline and its limits. |
