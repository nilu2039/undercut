"""Incident replays from OpenF1 (api.openf1.org, free for past sessions).

Each session's race control messages note every incident the stewards look at, with the cars, the turn and the
local time to the second:

    TURN 12 INCIDENT INVOLVING CARS 16 (LEC) AND 30 (LAW) NOTED - CAUSING A COLLISION (15:36:34)
    CAR 5 (BOR) TIME 1:28.993 DELETED - TRACK LIMITS AT TURN 1 LAP 15 14:24:36

`fetch_season` matches each decision to one of these (same session, its cars, then its turn, then the time
nearest the decision's own Time field), downloads position and telemetry for its cars from WINDOW seconds around
it and stores them in `replays`, plus one lap of positions per event as the track outline. OpenF1 refuses every
request while a live session runs, so run it outside race weekends' sessions; it is only ever called here, never
per API request.
"""

import datetime as dt
import logging
import re
import statistics
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import quote

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from undercut.config import get_settings
from undercut.db import get_engine
from undercut.decisions.scraper import PoliteClient
from undercut.laps import EVENT_NAMES, involved_cars
from undercut.models import Decision, Replay, TrackOutline

log = logging.getLogger(__name__)

OPENF1 = "https://api.openf1.org/v1"
DELAY_SECONDS = 2.5  # OpenF1 publishes no limits for free use; stay well under a few requests a second
WINDOW = (-10.0, 6.0)  # seconds around the incident
ON_TRACK_EXCLUDED = {
    "power_unit",
    "parc_ferme",
    "administrative",
    "technical",
    "media_commitments",
    "tyres",
    "misconduct",
    "other",
}

NOTED = re.compile(
    r"^(?:TURN (?P<turn>\d+) )?INCIDENT INVOLVING CARS? (?P<cars>.+?) NOTED(?: - (?P<offence>.+?))?"
    r"(?: \((?P<clock>\d{2}:\d{2}:\d{2})\))?$"  # early-2026 messages carry no time
)
DELETED = re.compile(
    r"^CAR (?P<cars>\d+ \(\w+\)) .*DELETED - TRACK LIMITS AT TURN (?P<turn>\d+) LAP \d+ "
    r"(?P<clock>\d{2}:\d{2}:\d{2})"
)
CAR = re.compile(r"(\d+) \((\w+)\)")
TURN = re.compile(r"(?i)\bturns? ?(\d+)")
# The last "**Time**": the header's (when the document was issued) comes first in most decisions, the
# incident's (local, to the minute) in the "No / Driver … Time … Session" block after it.
DECISION_TIME = re.compile(r"\*\*Time\*\*\s*(\d{1,2}):(\d{2})")
MAX_GAP = dt.timedelta(minutes=10)  # between the decision's incident time and race control's


@dataclass
class Incident:
    at: (
        dt.datetime
    )  # UTC: the time in the message, or when it was posted (a minute or more later) if it has none
    message: str
    cars: dict[int, str]  # car number -> driver code
    turn: int | None
    track_limits: bool  # a deleted lap rather than a noted incident
    exact: bool = True  # the message gives the incident's time


# what a replay's zero time is: race control's time for the incident; for a message without one, where the first
# two cars were closest in the minute the decision gives, or the middle of that minute (one car)
Timing = Literal["race_control", "closest_approach", "minute"]
ToUtc = Callable[[dt.time], dt.datetime]  # a local clock time during the session -> UTC


def session_clock(start_utc: dt.datetime, gmt_offset: str) -> ToUtc:
    """Converter for one session: OpenF1 gives its UTC start and offset ("-03:00:00"); clock times earlier than
    two hours before the local start are after midnight."""
    sign = -1 if gmt_offset.startswith("-") else 1
    h, m, _ = gmt_offset.lstrip("+-").split(":")
    offset = sign * dt.timedelta(hours=int(h), minutes=int(m))
    local_start = start_utc + offset

    def to_utc(clock: dt.time) -> dt.datetime:
        local = dt.datetime.combine(local_start.date(), clock, tzinfo=local_start.tzinfo)
        if local < local_start - dt.timedelta(hours=2):
            local += dt.timedelta(days=1)
        return local - offset

    return to_utc


def parse_incident(message: str, to_utc: ToUtc, posted: dt.datetime) -> Incident | None:
    """An incident from one race control message (posted at `posted`, UTC), or None for flags, penalties and
    everything else."""
    m = NOTED.match(message) or DELETED.match(message)
    if not m:
        return None
    cars = {int(n): code for n, code in CAR.findall(m["cars"])}
    turn = int(m["turn"]) if m["turn"] else None
    if not m["clock"]:
        return Incident(posted, message, cars, turn, False, exact=False)
    return Incident(to_utc(dt.time.fromisoformat(m["clock"])), message, cars, turn, m.re is DELETED)


def stated_time(text: str, to_utc: ToUtc) -> dt.datetime | None:
    """The start of the minute the decision gives as the incident's time, in UTC."""
    clocks = DECISION_TIME.findall(text)
    if not clocks or int(clocks[-1][0]) > 23:
        return None
    return to_utc(dt.time(int(clocks[-1][0]), int(clocks[-1][1])))


def closest_approach(a: list[dict[str, Any]], b: list[dict[str, Any]]) -> dt.datetime | None:
    """When two cars' OpenF1 positions were closest; samples are paired by time (within 0.3 s)."""
    b_at = [(dt.datetime.fromisoformat(p["date"]), p) for p in b]
    best: tuple[float, dt.datetime] | None = None
    for p in a:
        when = dt.datetime.fromisoformat(p["date"])
        near = min(b_at, key=lambda q: abs(q[0] - when), default=None)
        if near is None or abs(near[0] - when) > dt.timedelta(seconds=0.3):
            continue
        dist = (p["x"] - near[1]["x"]) ** 2 + (p["y"] - near[1]["y"]) ** 2
        if best is None or dist < best[0]:
            best = (dist, when)
    return best[1] if best else None


TITLE_NOISE = {"infringement", "decision", "alleged", "offence", "track", "limits", "time", "times", "laps"}


def match(
    incidents: list[Incident], cars: list[int], text: str, to_utc: ToUtc, title: str = ""
) -> Incident | None:
    """The incident a decision is about: it must involve the decision's first car; then prefer the most words
    shared with its title ("Unsafe release"), more of its cars, the turn it names, a deleted lap for
    track-limits decisions, and the time nearest its incident Time (never more than MAX_GAP away)."""
    if not cars:
        return None
    turn = int(t[1]) if (t := TURN.search(text)) else None
    track_limits = "track limits" in text.lower()
    stated = stated_time(text, to_utc)

    words = set(re.findall(r"[a-z]{4,}", title.lower())) - TITLE_NOISE

    def score(inc: Incident) -> tuple[int, int, int, int, float]:
        gap = abs((inc.at - stated).total_seconds()) if stated else 0.0
        same_words = len(words & set(re.findall(r"[a-z]{4,}", inc.message.lower())))
        shared = sum(c in inc.cars for c in cars)
        same_turn = turn is not None and inc.turn == turn
        return (-same_words, -shared, -same_turn, -(inc.track_limits == track_limits), gap)

    candidates = [
        inc
        for inc in incidents
        if cars[0] in inc.cars
        and (track_limits or not inc.track_limits)  # a deleted lap is only ever a track-limits decision
        and (stated is None or abs(inc.at - stated) <= MAX_GAP + dt.timedelta(minutes=1))
    ]
    return min(candidates, key=score) if candidates else None


# --- fetching ---------------------------------------------------------------------------------


def _client() -> PoliteClient:
    settings = get_settings().model_copy(update={"scraper_delay_seconds": DELAY_SECONDS})
    return PoliteClient(settings)


def _get(client: PoliteClient, endpoint: str, *filters: str, **params: str | int) -> list[dict[str, Any]]:
    """`filters` are OpenF1 comparisons kept literal in the URL ("date>2026-11-08T18:36:24+00:00")."""
    query = [f"{k}={quote(str(v))}" for k, v in params.items()] + [quote(f, safe="<>=") for f in filters]
    try:
        data: list[dict[str, Any]] = client.get(f"{OPENF1}/{endpoint}?{'&'.join(query)}").json()
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:  # OpenF1's answer to a query with no rows
            return []
        if exc.response.status_code == 401:
            raise RuntimeError("OpenF1 refuses requests during a live session; run again later") from exc
        raise
    return data


def _window(
    client: PoliteClient, endpoint: str, key: int, car: int, start: dt.datetime, end: dt.datetime
) -> list[dict[str, Any]]:
    return _get(
        client,
        endpoint,
        f"date>{start.isoformat()}",
        f"date<{end.isoformat()}",
        session_key=key,
        driver_number=car,
    )


def _between(samples: list[dict[str, Any]], span: tuple[dt.datetime, dt.datetime]) -> list[dict[str, Any]]:
    return [x for x in samples if span[0] <= dt.datetime.fromisoformat(x["date"]) <= span[1]]


def _seconds_from(at: dt.datetime, sample: dict[str, Any]) -> float:
    return round((dt.datetime.fromisoformat(sample["date"]) - at).total_seconds(), 2)


def replay_data(
    client: PoliteClient, session_key: int, incident: Incident, stated: dt.datetime | None
) -> tuple[dt.datetime, dict[str, Any]] | None:
    """The replay's zero time and its data. A message with a time gives zero directly; without one, the whole
    minute the decision gives is fetched and zero is where the first two cars were closest ("closest_approach")
    or, for one car, the middle of that minute ("minute"). None when neither has a time."""
    before, after = (dt.timedelta(seconds=s) for s in WINDOW)
    timing: Timing
    if incident.exact:
        at, start, end, timing = incident.at, incident.at + before, incident.at + after, "race_control"
    elif stated is not None:
        minute = dt.timedelta(minutes=1)
        at, start, end, timing = stated + minute / 2, stated + before, stated + minute + after, "minute"
    else:
        return None
    raw = {
        n: (
            _window(client, "location", session_key, n, start, end),
            _window(client, "car_data", session_key, n, start, end),
        )
        for n in incident.cars
    }
    if timing == "minute" and len(raw) >= 2:
        first, second = list(raw.values())[:2]
        if closest := closest_approach(first[0], second[0]):
            at, timing = closest, "closest_approach"
            keep = (at + before, at + after)
            raw = {n: (_between(pos, keep), _between(tel, keep)) for n, (pos, tel) in raw.items()}
    cars: list[dict[str, Any]] = []
    for number, code in incident.cars.items():
        pos, tel = raw[number]
        cars.append(
            {
                "car_number": number,
                "driver_code": code,
                "pos": {
                    "t": [_seconds_from(at, p) for p in pos],
                    "x": [p["x"] for p in pos],
                    "y": [p["y"] for p in pos],
                },
                "tel": {
                    "t": [_seconds_from(at, s) for s in tel],
                    "speed": [s["speed"] for s in tel],
                    "throttle": [s["throttle"] for s in tel],
                    "brake": [s["brake"] for s in tel],
                    "gear": [s["n_gear"] for s in tel],
                },
            }
        )
    return at, {"timing": timing, "cars": cars}


def lap_at(client: PoliteClient, session_key: int, car: int, at: dt.datetime) -> int | None:
    """The lap `car` was on at `at`: the last lap it started before then."""
    laps = _get(client, "laps", f"date_start<={at.isoformat()}", session_key=session_key, driver_number=car)
    return max((lp["lap_number"] for lp in laps), default=None)


def track_outline(client: PoliteClient, session_key: int) -> list[list[int]]:
    """Positions of one car over a typical lap of the session (the race's median lap of its winner's laps)."""
    laps = [lp for lp in _get(client, "laps", session_key=session_key, lap_number=10) if lp.get("lap_duration")]
    if not laps:
        return []
    lap = min(laps, key=lambda lp: abs(lp["lap_duration"] - statistics.median(x["lap_duration"] for x in laps)))
    start = dt.datetime.fromisoformat(lap["date_start"])
    end = start + dt.timedelta(seconds=lap["lap_duration"])
    points = _get(
        client,
        "location",
        f"date>{start.isoformat()}",
        f"date<{end.isoformat()}",
        session_key=session_key,
        driver_number=lap["driver_number"],
    )
    return [[p["x"], p["y"]] for p in points]


# Decisions' session names for each OpenF1 session; practice starts on the reconnaissance laps are logged in the
# race's (or sprint's) race control messages.
SESSION_NAMES = {
    "Race": ["Race", "Reconnaissance Laps", "Reconnaissance laps - Race", "Grid Procedure"],
    "Sprint": ["Sprint", "Reconnaissance laps – Sprint"],
}


def _session_names(name: str) -> list[str]:
    """OpenF1's "Practice 1" is "Free Practice 1" (sometimes "Practice 1") in decisions."""
    return [name, f"Free {name}"] if name.startswith("Practice") else SESSION_NAMES.get(name, [name])


def fetch_season(season: int, event_filter: str | None = None) -> dict[str, int]:
    """Store replays for on-track decisions that have none yet. Returns counts: matched, unmatched, sessions."""
    counts = {"matched": 0, "unmatched": 0, "sessions": 0}
    client = _client()
    try:
        with Session(get_engine()) as session:
            todo = session.scalars(
                select(Decision)
                .outerjoin(Replay, Replay.decision_id == Decision.id)
                .where(Decision.season == season, Replay.id.is_(None), Decision.session.is_not(None))
                .where(Decision.offence_type.is_(None) | Decision.offence_type.not_in(ON_TRACK_EXCLUDED))
            ).all()
            meetings = {m["meeting_key"]: m["meeting_name"] for m in _get(client, "meetings", year=season)}
            for s in _get(client, "sessions", year=season):
                if s.get("is_cancelled") or s["meeting_key"] not in meetings:
                    continue
                name: str = meetings[s["meeting_key"]]
                event = EVENT_NAMES.get(name, name)
                if event_filter and event_filter.lower() not in event.lower():
                    continue
                names = _session_names(s["session_name"])
                decisions = [d for d in todo if d.event == event and d.session in names]
                if not decisions:
                    continue
                counts["sessions"] += 1
                _fetch_session(client, session, s, event, decisions, counts)
                if s["session_name"] == "Race":
                    _store_outline(client, session, season, event, s["session_key"])
    finally:
        client.close()
    return counts


def _fetch_session(
    client: PoliteClient,
    session: Session,
    s: dict[str, Any],
    event: str,
    decisions: list[Decision],
    counts: dict[str, int],
) -> None:
    to_utc = session_clock(dt.datetime.fromisoformat(s["date_start"]), s["gmt_offset"])
    incidents = [
        inc
        for m in _get(client, "race_control", session_key=s["session_key"])
        if (inc := parse_incident(m["message"], to_utc, dt.datetime.fromisoformat(m["date"])))
    ]
    for d in decisions:
        inc = match(incidents, involved_cars(d.full_text, d.car_number), d.full_text, to_utc, d.title)
        if inc is None:
            counts["unmatched"] += 1
            log.info("%s: no race control incident", d.ref)
            continue
        found = replay_data(client, s["session_key"], inc, stated_time(d.full_text, to_utc))
        if found is None or not any(car["pos"]["t"] for car in found[1]["cars"]):
            counts["no data"] = counts.get("no data", 0) + 1
            log.info("%s: no positions (or no time) for %s", d.ref, inc.message)
            continue
        at, data = found
        lap = lap_at(client, s["session_key"], data["cars"][0]["car_number"], at)
        session.add(Replay(decision_id=d.id, at=at, message=inc.message, turn=inc.turn, lap=lap, data=data))
        session.commit()
        counts["matched"] += 1
        log.info("%s: %s", d.ref, inc.message)


def _store_outline(client: PoliteClient, session: Session, season: int, event: str, session_key: int) -> None:
    stored = select(TrackOutline.id).where(TrackOutline.season == season, TrackOutline.event == event)
    if session.scalar(stored):
        return
    points = track_outline(client, session_key)
    if points:
        session.add(TrackOutline(season=season, event=event, points=points))
        session.commit()


# --- reading ----------------------------------------------------------------------------------


@dataclass
class ReplayView:
    ref: str
    at: dt.datetime
    message: str
    turn: int | None
    lap: int | None
    timing: Timing
    track: list[list[int]]
    cars: list[dict[str, Any]]


def replay(ref: str) -> ReplayView | None:
    """The stored replay for a decision, with its event's track outline; None if there is none."""
    with Session(get_engine()) as session:
        row = session.execute(
            select(Replay, Decision.season, Decision.event)
            .join(Decision, Decision.id == Replay.decision_id)
            .where(Decision.ref == ref)
        ).first()
        if row is None:
            return None
        rep, season, event = row
        track = session.scalar(
            select(TrackOutline.points).where(TrackOutline.season == season, TrackOutline.event == event)
        )
        timing: Timing = rep.data.get("timing", "race_control")  # stored before untimed messages were handled
        return ReplayView(ref, rep.at, rep.message, rep.turn, rep.lap, timing, track or [], rep.data["cars"])
