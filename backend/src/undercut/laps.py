"""Lap-by-lap race positions from Jolpica (the Ergast-compatible API) for decisions about a race.

`fetch_season` stores every race's laps in `race_laps` once (Jolpica allows ~500 requests an hour, so it is
never called per API request). The incident lap comes from the decision's OpenF1 replay (replays.py) when it has
one, else from a lap the decision states ("on Lap 33").
"""

import logging
import re
from dataclasses import dataclass
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from undercut.config import get_settings
from undercut.db import get_engine
from undercut.decisions.scraper import PoliteClient
from undercut.models import Decision, RaceLap, Replay

log = logging.getLogger(__name__)

JOLPICA = "https://api.jolpi.ca/ergast/f1"
PAGE = 100  # Jolpica's maximum page size
# Jolpica race names that differ from the FIA event names in decisions.
EVENT_NAMES = {
    "Brazilian Grand Prix": "São Paulo Grand Prix",
    "Barcelona Grand Prix": "Barcelona-Catalunya Grand Prix",
    "Bahrain Grand Prix in Malaysia": "Bahrain Grand Prix",
}


STATED_LAP = re.compile(r"\b[Ll]ap\s+(\d{1,2})\b")
FACT = re.compile(r"\*\*Fact\*\*(.*?)(?:\*\*|$)", re.S)
CARS = re.compile(r"\bCars?\s+(\d{1,2})((?:\s*(?:,|and|&)\s*\d{1,2})*)")


def stated_lap(full_text: str, laps: int) -> int | None:
    """The first lap the decision names ("exited the Pit Lane on Lap 33"), if it is a lap of the race."""
    m = STATED_LAP.search(full_text)
    return int(m[1]) if m and 1 <= int(m[1]) <= laps else None


def involved_cars(full_text: str, car_number: int | None) -> list[int]:
    """The decision's car plus every car its Fact names ("Car 16 made contact with Car 30")."""
    cars = [car_number] if car_number else []
    if fact := FACT.search(full_text):
        for first, rest in CARS.findall(fact[1]):
            cars += [int(first), *(int(n) for n in re.findall(r"\d+", rest))]
    return list(dict.fromkeys(cars))


# --- fetching ---------------------------------------------------------------------------------


def _get(client: PoliteClient, path: str, offset: int = 0) -> dict[str, Any]:
    data: dict[str, Any] = client.get(f"{JOLPICA}/{path}.json?limit={PAGE}&offset={offset}").json()
    return data["MRData"]


def _pages(client: PoliteClient, path: str, key: str) -> list[dict[str, Any]]:
    """Every item under Races[0][key] across pages (laps run to ~1,400 timings a race, 100 per page)."""
    items: list[dict[str, Any]] = []
    offset, total = 0, 1
    while offset < total:
        data = _get(client, path, offset)
        total = int(data["total"])
        races: list[dict[str, Any]] = data["RaceTable"]["Races"]
        if not races:
            break
        items += races[0].get(key, [])
        offset += PAGE
    return items


def _race_rows(client: PoliteClient, season: int, rnd: str, event: str) -> list[RaceLap]:
    results = _pages(client, f"{season}/{rnd}/results", "Results")
    cars = {r["Driver"]["driverId"]: (int(r["number"]), r["Driver"].get("code", "")) for r in results}
    laps = _pages(client, f"{season}/{rnd}/laps", "Laps")
    rows: list[RaceLap] = []
    for lap in laps:
        for t in lap["Timings"]:  # one per car still running
            if t["driverId"] not in cars:
                log.warning("%s %s: %s has laps but no result; skipped", season, event, t["driverId"])
                continue
            number, code = cars[t["driverId"]]
            rows.append(
                RaceLap(
                    season=season,
                    event=event,
                    car_number=number,
                    driver_code=code,
                    lap=int(lap["number"]),
                    position=int(t["position"]),
                )
            )
    return rows


def fetch_season(season: int, refetch: bool = False) -> dict[str, int]:
    """Store laps for every finished race of the season not yet in race_laps. Returns laps stored per event."""
    client = PoliteClient(get_settings())
    stored: dict[str, int] = {}
    try:
        # the winner of every finished race
        races: list[dict[str, Any]] = _get(client, f"{season}/results/1")["RaceTable"]["Races"]
        with Session(get_engine()) as session:
            have = set(session.scalars(select(RaceLap.event).where(RaceLap.season == season).distinct()))
            for race in races:
                name: str = race["raceName"]
                event = EVENT_NAMES.get(name, name)
                if event in have and not refetch:
                    continue
                known = select(Decision.id).where(Decision.season == season, Decision.event == event)
                if not session.scalar(known):
                    log.warning("%s %s: no decisions use this event name; add to EVENT_NAMES?", season, event)
                rows = _race_rows(client, season, race["round"], event)
                session.execute(delete(RaceLap).where(RaceLap.season == season, RaceLap.event == event))
                session.add_all(rows)
                session.commit()
                stored[event] = len(rows)
                log.info("%s %s: %d laps", season, event, len(rows))
    finally:
        client.close()
    return stored


# --- reading ----------------------------------------------------------------------------------


@dataclass
class CarPositions:
    car_number: int
    driver_code: str
    involved: bool
    positions: list[int]  # position at the end of lap 1, 2, ...; shorter if the car retired


@dataclass
class RacePositions:
    ref: str
    event: str
    laps: int
    incident_lap: int | None  # from its OpenF1 replay, else a lap the decision states
    cars: list[CarPositions]


def race_positions(ref: str) -> RacePositions | None:
    """Each car's lap-by-lap position in the decision's race; None if not a race decision or no laps."""
    with Session(get_engine()) as session:
        decision = session.scalar(select(Decision).where(Decision.ref == ref))
        if decision is None or decision.session != "Race":
            return None
        rows = session.scalars(
            select(RaceLap)
            .where(RaceLap.season == decision.season, RaceLap.event == decision.event)
            .order_by(RaceLap.car_number, RaceLap.lap)
        ).all()
        if not rows:
            return None
        by_car: dict[int, list[RaceLap]] = {}
        for row in rows:
            by_car.setdefault(row.car_number, []).append(row)
        involved = [c for c in involved_cars(decision.full_text, decision.car_number) if c in by_car]
        cars = [
            CarPositions(car, laps[0].driver_code, car in involved, [r.position for r in laps])
            for car, laps in by_car.items()
        ]
        cars.sort(key=lambda c: (-len(c.positions), c.positions[-1]))  # finishing order
        laps = max(r.lap for r in rows)
        replay_lap = session.scalar(select(Replay.lap).where(Replay.decision_id == decision.id))
        return RacePositions(
            ref, decision.event, laps, replay_lap or stated_lap(decision.full_text, laps), cars
        )
