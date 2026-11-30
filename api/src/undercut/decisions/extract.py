"""LLM extraction of offence, penalty and outcome from a stewards' decision (OpenAI via LangChain).

Fills `offence_type`, `penalty_type`, `penalty_value`, `penalty_points`, `outcome` for decisions
where `outcome` is NULL. The categories are fixed lists (see the Literal types) so consistency
questions can be answered with SQL; `other` exists so the model never forces a fit.
Re-ingesting decisions replaces rows, so run `undercut extract` again after ingest.
"""

import logging
from functools import lru_cache
from typing import Any, Literal

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import text

from undercut.config import get_settings
from undercut.db import get_engine

MODEL = "gpt-5.4-mini"
MAX_CHARS = 12000  # decisions average ~1,300 chars; the longest carry big lap-time tables

log = logging.getLogger(__name__)

OffenceType = Literal[
    "track_limits",
    "leaving_track_advantage",
    "rejoining_unsafely",
    "causing_collision",
    "defending_moves",
    "erratic_or_slow_driving",
    "impeding",
    "yellow_flags",
    "blue_flags",
    "red_flag_or_light",
    "safety_car_vsc",
    "start_procedure",
    "race_director_instructions",
    "pit_lane_speeding",
    "unsafe_release",
    "pit_lane_other",
    "power_unit",
    "parc_ferme",
    "technical",
    "tyres",
    "unsafe_act",
    "media_commitments",
    "misconduct",
    "administrative",
    "other",
]
PenaltyType = Literal[
    "time_penalty",
    "drive_through",
    "stop_and_go",
    "grid_drop",
    "pit_lane_start",
    "lap_time_deleted",
    "disqualified",
    "fine",
    "reprimand",
    "warning",
    "none",
    "other",
]
Outcome = Literal["penalty", "no_further_action", "no_penalty", "administrative"]


class Extraction(BaseModel):
    offence_type: OffenceType = Field(description="The one offence that drove the decision.")
    penalty_type: PenaltyType = Field(description="The main penalty; 'none' if nothing was imposed.")
    penalty_value: str | None = Field(
        description="Short amount and target, e.g. '10 s', '5 grid places', 'team fined €30,000 (€20,000 "
        "suspended)', 'driving reprimand'. Null when no penalty."
    )
    penalty_points: int | None = Field(description="Penalty points imposed on the driver, else null.")
    outcome: Outcome


INSTRUCTIONS = """You classify FIA Formula 1 stewards' decisions. Read the decision and fill the fields.

Offence rules:
- track_limits: leaving the track without a justifiable reason (incl. "multiple times"), and lap times
  deleted for track limits. Lap times deleted for yellow / double yellow flags are yellow_flags.
- leaving_track_advantage: leaving the track and gaining an (lasting) advantage.
- causing_collision: collisions and "incident with Car X" contact.
- defending_moves: forcing another car off, more than one change of direction, moving under braking.
- erratic_or_slow_driving: erratic or unnecessarily slow driving NOT under Safety Car / VSC.
- safety_car_vsc: SC/VSC procedures, SC2-SC1 or ECU minimum times, slow or erratic driving behind SC/VSC,
  overtaking the Safety Car.
- unsafe_release: any pit or garage release breach (B1.6.2), incl. "released in an unsafe condition",
  and a car released from its pit stop with equipment still attached even when titled "Unsafe act".
- start_procedure: starting/grid procedure and practice starts, even when cited as Race Director instructions.
  A title like "Failure to follow Race Director's Instruction - Practice Start" is start_procedure.
- race_director_instructions: any other failure to follow the Race Director's instructions or event notes;
  never a practice start.
- pit_lane_other: pit entry white line, reversing in the pit lane, pit exit incidents, even when cited as
  Race Director instructions.
- power_unit: changes of power unit (PU) elements. parc_ferme: changes made under parc fermé. If both
  apply, pick the one that produced the penalty (a pit-lane start means parc_ferme).
- technical: car legality / technical non-conformity. unsafe_act: unsafe acts, driving an unsafe car on
  track, abandoning the car incorrectly. NOT pit stops: a car released with a jack, blower or other
  equipment still attached is unsafe_release, whatever the title says. misconduct: ISC 12.2.1 l) conduct.
  media_commitments: media or post-race duties.
- tyres: tyre allocation, use or return of tyres (Section B tyre articles), not car legality.
- red_flag_or_light: any red-flag procedure breach (incl. working on the car during a suspension) and
  the red light at pit exit.
- administrative: decisions that judge no offence (permission to start, 107% rule, driver change).

Penalty rules: give the main sporting penalty; a fine on a team or driver is 'fine'; 'formal warning' is
'warning'; penalty points are separate (penalty_points), not a penalty_type.
Outcome: penalty = a penalty imposed; no_further_action = investigated, no breach found or NFA;
no_penalty = a breach found but no penalty applied; administrative = no offence judged."""


@lru_cache
def _llm() -> ChatOpenAI:
    key = get_settings().openai_api_key
    if not key:
        raise RuntimeError("extraction needs OPENAI_API_KEY in .env")
    return ChatOpenAI(model=MODEL, api_key=SecretStr(key))


def _classify(document: str) -> Extraction:
    llm: Any = _llm()  # langchain's with_structured_output is partially typed: read via Any, check below
    result: object = llm.with_structured_output(Extraction).invoke(
        [("system", INSTRUCTIONS), ("user", document[:MAX_CHARS])]
    )
    if not isinstance(result, Extraction):
        raise TypeError(f"unexpected structured output: {type(result).__name__}")
    return result


def document_text(title: str, decision: str | None, full_text: str) -> str:
    """What the model reads: title, the Decision field (often clearer than the PDF layout), full text."""
    return f"Title: {title}\nDecision: {decision or '-'}\n\n{full_text}"


def apply_title_rules(title: str, result: Extraction) -> Extraction:
    """Fixed rules the model kept getting wrong despite the prompt (the title is unambiguous)."""
    if "practice start" in title.lower():  # the decision text cites "Race Director's instructions"
        result.offence_type = "start_procedure"
    return result


def extract(title: str, decision: str | None, full_text: str) -> Extraction:
    return apply_title_rules(title, _classify(document_text(title, decision, full_text)))


def extract_missing(limit: int | None = None) -> int:
    """Extract every decision whose `outcome` is NULL; commits each row. Returns how many were done."""
    with get_engine().connect() as conn:
        rows = conn.execute(
            text("SELECT id, title, decision_text, full_text FROM decisions WHERE outcome IS NULL ORDER BY id")
        ).all()
    rows = rows[:limit] if limit is not None else rows
    update = text(
        "UPDATE decisions SET offence_type = :offence_type, penalty_type = :penalty_type,"
        " penalty_value = :penalty_value, penalty_points = :penalty_points, outcome = :outcome WHERE id = :id"
    )
    for i, row in enumerate(rows, 1):
        result = extract(row.title, row.decision_text, row.full_text)
        with get_engine().begin() as conn:
            conn.execute(update, {"id": row.id, **result.model_dump()})
        if i % 25 == 0 or i == len(rows):
            log.info("extracted %d/%d", i, len(rows))
    return len(rows)
