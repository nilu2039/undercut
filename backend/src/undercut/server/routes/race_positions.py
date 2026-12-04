from fastapi import APIRouter, HTTPException, Query

from undercut import laps
from undercut.server.schemas import CarPositions, RacePositions

router = APIRouter(tags=["race positions"])


@router.get("/race-positions")
def race_positions(ref: str = Query(min_length=3, max_length=200)) -> RacePositions:
    """Lap-by-lap positions of every car in the race a decision is about, with the incident's lap."""
    result = laps.race_positions(ref)
    if result is None:
        raise HTTPException(404, "no race positions for this decision")
    return RacePositions(
        ref=result.ref,
        event=result.event,
        laps=result.laps,
        incident_lap=result.incident_lap,
        cars=[CarPositions(**vars(c)) for c in result.cars],
    )
