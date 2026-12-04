# GET /replay

**In plain words:** For a stewards' decision about something that happened on track, the race
control message that noted the incident, and 16 seconds of every involved car's position and
telemetry (speed, throttle, brake, gear) around it, plus the circuit's outline. Use it to replay the
incident next to the decision.

| Metadata | Value |
| --- | --- |
| Last updated | 2026-12-04 |
| Availability | All environments; needs `uv run undercut fetch-replays` to have stored the decision's replay |

## Endpoint and access

| Property | Value |
| --- | --- |
| Method | `GET` (no `HEAD`: returns `405`) |
| URL | `/replay` |
| Authentication | None |
| Persistent side effects | None |
| OpenAI calls | None |
| Caching / rate limit | None (one database read) |

## Query parameters

| Name | Type | Required | Default | Rules and meaning |
| --- | --- | --- | --- | --- |
| `ref` | string | Yes | — | 3–200 characters. A decision [ref](../README.md#document-refs), e.g. `2026/São Paulo Grand Prix/79`. URL-encode it. |

```sh
curl 'http://127.0.0.1:8000/replay?ref=2026%2FS%C3%A3o%20Paulo%20Grand%20Prix%2F79'
```

## Success response — 200 OK

About 9 KB for two cars.

| Field | Type | Nullable | Meaning |
| --- | --- | --- | --- |
| `ref` | string | No | The decision ref asked for. |
| `at` | string (ISO 8601, UTC) | No | The time axis's zero; `timing` says what it is. |
| `message` | string | No | The race control message the decision was matched to. Its clock time is local. |
| `turn` | integer | Yes | The turn the message names; `null` for pit-lane and start incidents. |
| `timing` | string | No | `race_control`: the time in the message, to the second. Messages without a time (mostly early 2026) give `closest_approach`: where the first two cars were closest in the minute the decision gives (−10 to +6 s around it), or `minute` (one car): the middle of that minute, with the whole minute shown (about −40 to +36 s). |
| `lap` | integer | Yes | The lap the decision's car was on at `at`; `null` before its first lap (reconnaissance laps, pit lane before the start). |
| `track` | array of `[x, y]` | No | One lap of positions in OpenF1's track coordinates (decimetres, y up), to draw the circuit; empty if no outline is stored for the event. |
| `cars` | array | No | Every car the message names, the decision's car first. |
| `cars[].car_number` | integer | No | Car number. |
| `cars[].driver_code` | string | No | Driver code from the message, e.g. `LEC`. |
| `cars[].pos.t` / `.x` / `.y` | number arrays | No | Positions about 4 times a second: seconds from `at` (−10 to +6, or the whole minute for `minute`) and track coordinates. |
| `cars[].tel.t` | number array | No | Seconds from `at` of each telemetry sample (about 4 a second). |
| `cars[].tel.speed` / `.throttle` / `.brake` / `.gear` | integer arrays | No | km/h, throttle %, brake (`0` or `100`) and gear, one per `tel.t`. |

Real response for the example above, arrays cut to two samples and one car:

```json
{
  "ref": "2026/São Paulo Grand Prix/79",
  "at": "2026-11-08T18:36:34Z",
  "message": "TURN 12 INCIDENT INVOLVING CARS 16 (LEC) AND 30 (LAW) NOTED - CAUSING A COLLISION (15:36:34)",
  "turn": 12,
  "lap": 69,
  "timing": "race_control",
  "track": [[-3561, -5715], [-3488, -5996]],
  "cars": [
    {
      "car_number": 16,
      "driver_code": "LEC",
      "pos": {"t": [-9.98, -8.94], "x": [-2542, -2863], "y": [-1299, -938]},
      "tel": {"t": [-9.94, -8.98], "speed": [128, 156], "throttle": [61, 76], "brake": [0, 0], "gear": [3, 4]}
    }
  ]
}
```

## Error responses

| HTTP status | Body | When | Client action |
| --- | --- | --- | --- |
| 404 | `{"detail": "no replay for this decision"}` | Unknown ref, an off-track decision (power unit, parc fermé, media…), a decision that names no single car (tables of deleted lap times), or no race control message matched it. | Don't show a replay. |
| 422 | [Validation error](../README.md#shared-errors), `loc: ["query", "ref"]` | `ref` missing, shorter than 3 or longer than 200 characters. | Fix the ref. |
| 500 | Plain text `Internal Server Error` | Database unreachable. | Retry later. |

## Backend workflow

1. `uv run undercut fetch-replays [--event NAME]` (run after each race weekend, outside live
   sessions) reads every session's race control messages from [OpenF1](https://openf1.org) and
   keeps the incidents: `… INCIDENT INVOLVING CAR(S) … NOTED … (hh:mm:ss)` and
   `CAR n (XXX) … DELETED - TRACK LIMITS AT TURN n LAP n hh:mm:ss`. Many noted messages carry
   no `(hh:mm:ss)` (most up to the Canadian GP, a few later); for those the time the message was
   posted (a minute or more after the incident) is used for matching.
2. Each on-track decision without a replay is matched to one incident in its session: the incident
   must involve the decision's car and be within 10 minutes of the decision's incident time (the
   `Time` in its "No / Driver" block, not the header's issue time). A deleted lap only matches a
   decision about track limits. Among those, the most words
   shared with the decision's title wins, then more of its cars, the turn it names, a deleted lap
   for track-limits decisions, and the nearest time.
3. For the match it downloads positions and car data for each named car from 10 s before to 6 s
   after the message's time. Without a time it downloads the whole minute the decision gives and
   sets zero at the two cars' closest point (or the minute's middle for one car). It also stores
   the lap the decision's car was on. The race's median
   lap 10 of the first car becomes the event's track outline (`track_outlines`).
4. This endpoint only reads those tables; it never calls OpenF1.

## Client integration notes

- Call it for each decision cited by [/ask](../ask/ask-question.md) and show a replay only on `200`.
- Positions arrive about 4 times a second (about 20 m apart at 280 km/h): interpolate between
  samples when animating. Flip `y` for screen coordinates (track y points up).
- Zoom to the cars' positions rather than the whole track; at full-track scale two cars a few
  metres apart are one dot.

## Edge cases and limitations

- Coverage is partial: decisions about tables of deleted lap times or double yellows (many cars),
  automatic pit-lane speeding fines (race control logs no "noted" message) and incidents with no
  message nearby have no replay.
- OpenF1 refuses every request while any live session runs, including for past sessions, so
  `fetch-replays` fails during race weekends' sessions; re-running continues where it stopped.
- Re-ingesting decisions (`ingest-decisions`) deletes their replays with them; run
  `fetch-replays` again.
- Data comes from F1's timing feed via OpenF1, an unofficial community API.

## Related endpoints and evidence

- [Race positions](../race-positions/get-race-positions.md) takes its `incident_lap` from the replay's `lap`.
- Implementation: [route](../../../backend/src/undercut/server/routes/replay.py),
  [replays](../../../backend/src/undercut/replays.py).
- Verification: [API tests](../../../backend/tests/test_api.py), [parsing and matching tests](../../../backend/tests/test_replays.py).

## Changelog

| Date | Change |
| --- | --- |
| 2026-12-04 | `timing`: replays for race control messages without a time. |
| 2026-12-04 | Created: incident replays from OpenF1 race control, positions and car data. |
