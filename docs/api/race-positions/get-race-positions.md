# GET /race-positions

**In plain words:** For a stewards' decision about a race, every car's position at the end of each
lap, which cars the decision is about, and the incident's lap when the decision states it. Use it to
draw a lap-by-lap position chart next to a decision.

| Metadata | Value |
| --- | --- |
| Last updated | 2026-12-04 |
| Availability | All environments; needs `uv run undercut fetch-laps` to have stored the race |

## Endpoint and access

| Property | Value |
| --- | --- |
| Method | `GET` (no `HEAD`: returns `405`) |
| URL | `/race-positions` |
| Authentication | None |
| Persistent side effects | None |
| OpenAI calls | None |
| Caching / rate limit | None (one database read) |

## Query parameters

| Name | Type | Required | Default | Rules and meaning |
| --- | --- | --- | --- | --- |
| `ref` | string | Yes | — | 3–200 characters. A decision [ref](../README.md#document-refs), e.g. `2026/São Paulo Grand Prix/79`. URL-encode it. |

```sh
curl 'http://127.0.0.1:8000/race-positions?ref=2026%2FS%C3%A3o%20Paulo%20Grand%20Prix%2F79'
```

## Success response — 200 OK

| Field | Type | Nullable | Meaning |
| --- | --- | --- | --- |
| `ref` | string | No | The decision ref asked for. |
| `event` | string | No | The event, as decisions name it. |
| `laps` | integer | No | Laps in the race (the most any car completed). |
| `incident_lap` | integer | Yes | The lap of the incident: from the decision's [replay](../replay/get-replay.md) when it has one, else the first lap its text names ("exited the Pit Lane on Lap 33"); `null` otherwise. |
| `cars` | array | No | Every classified car, in finishing order (cars that completed more laps first). |
| `cars[].car_number` | integer | No | Car number. |
| `cars[].driver_code` | string | No | Three-letter driver code, e.g. `LEC`. |
| `cars[].involved` | boolean | No | `true` for the decision's car and every car its Fact names ("Car 16 made contact with Car 30"). |
| `cars[].positions` | integer array | No | Position at the end of lap 1, 2, …; shorter than `laps` if the car retired. |

Real response for the example above (first two cars, positions cut to three laps):

```json
{
  "ref": "2026/São Paulo Grand Prix/79",
  "event": "São Paulo Grand Prix",
  "laps": 71,
  "incident_lap": 69,
  "cars": [
    {"car_number": 1, "driver_code": "NOR", "involved": false, "positions": [3, 3, 3]},
    {"car_number": 3, "driver_code": "VER", "involved": false, "positions": [13, 11, 9]}
  ]
}
```

## Error responses

| HTTP status | Body | When | Client action |
| --- | --- | --- | --- |
| 404 | `{"detail": "no race positions for this decision"}` | Unknown ref, a decision about another session (qualifying, practice, sprint…), or a race whose laps are not stored yet. | Don't show a chart. |
| 422 | [Validation error](../README.md#shared-errors), `loc: ["query", "ref"]` | `ref` missing, shorter than 3 or longer than 200 characters. | Fix the ref. |
| 500 | Plain text `Internal Server Error` | Database unreachable. | Retry later. |

## Backend workflow

1. `uv run undercut fetch-laps` (run after each race) downloads each finished race once from
   [Jolpica](https://github.com/jolpica/jolpica-f1), the free Ergast-compatible API: results (car
   numbers, driver codes) and lap-by-lap positions. It stores one row per car per lap in
   `race_laps`. The endpoint itself never calls Jolpica.
2. The endpoint reads the decision, returns `404` unless its session is `Race`, then reads the
   race's laps. `involved` cars come from the decision's car and the cars its Fact names; the
   incident lap is the replay's lap if there is one, else the first `Lap N` in its text.

## Client integration notes

- Call it for each decision cited by [/ask](../ask/ask-question.md) and show a chart only on `200`;
  most decisions are not about a race and return `404`.
- Highlight `involved` cars and grey out the rest; mark `incident_lap` when present.

## Edge cases and limitations

- Only the race (`session` = `Race`). Sprint laps are not in Jolpica's lap data.
- Multi-driver decisions (track limits tables) mark no car as involved unless the Fact names one.
- Positions are at each lap's end, so a pass and re-pass within one lap does not show.
- Jolpica race names that differ from the FIA's are mapped in `laps.EVENT_NAMES` (São Paulo,
  Barcelona-Catalunya, Bahrain). A new mismatch logs a warning during `fetch-laps`, and that race's
  decisions return `404` until it is mapped.

## Related endpoints and evidence

- [Ask](../ask/ask-question.md) returns the decision refs this endpoint takes; [replay](../replay/get-replay.md) gives the exact incident lap.
- Implementation: [route](../../../backend/src/undercut/server/routes/race_positions.py),
  [laps](../../../backend/src/undercut/laps.py).
- Verification: [API tests](../../../backend/tests/test_api.py), [lap matching tests](../../../backend/tests/test_laps.py).

## Changelog

| Date | Change |
| --- | --- |
| 2026-12-04 | Created: lap-by-lap race positions for a decision, from Jolpica. |
