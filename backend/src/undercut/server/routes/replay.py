from fastapi import APIRouter, HTTPException, Query

from undercut import replays
from undercut.server.schemas import ReplayCar, ReplayResponse

router = APIRouter(tags=["replay"])


@router.get("/replay")
def replay(ref: str = Query(min_length=3, max_length=200)) -> ReplayResponse:
    """Car positions and telemetry around the incident a decision is about, from OpenF1."""
    found = replays.replay(ref)
    if found is None:
        raise HTTPException(404, "no replay for this decision")
    return ReplayResponse(
        ref=found.ref,
        at=found.at,
        message=found.message,
        turn=found.turn,
        lap=found.lap,
        timing=found.timing,
        track=found.track,
        cars=[ReplayCar.model_validate(c) for c in found.cars],
    )
