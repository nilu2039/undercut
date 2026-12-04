import datetime as dt

from undercut.replays import Incident, closest_approach, match, parse_incident, session_clock, stated_time

# São Paulo race: 14:00 local (UTC-3) start
TO_UTC = session_clock(dt.datetime(2026, 11, 8, 17, 0, tzinfo=dt.UTC), "-03:00:00")
SP79 = "**Time** 15:36 **Session** Race **Fact** Car 16 made contact with Car 30 in turn 12. **Infringement**"


def utc(h: int, m: int, s: int = 0) -> dt.datetime:
    return dt.datetime(2026, 11, 8, h, m, s, tzinfo=dt.UTC)


POSTED = utc(18, 37, 47)


def test_session_clock() -> None:
    assert TO_UTC(dt.time(15, 36, 34)) == utc(18, 36, 34)
    vegas = session_clock(dt.datetime(2026, 11, 22, 4, 0, tzinfo=dt.UTC), "-08:00:00")  # 20:00 local
    assert vegas(dt.time(0, 10)) == dt.datetime(2026, 11, 22, 8, 10, tzinfo=dt.UTC)  # after local midnight


def test_parse_incident() -> None:
    noted = "TURN 12 INCIDENT INVOLVING CARS 16 (LEC) AND 30 (LAW) NOTED - CAUSING A COLLISION (15:36:34)"
    inc = parse_incident(noted, TO_UTC, POSTED)
    assert inc == Incident(utc(18, 36, 34), noted, {16: "LEC", 30: "LAW"}, 12, False)
    deleted = "CAR 5 (BOR) TIME 1:28.993 DELETED - TRACK LIMITS AT TURN 1 LAP 15 14:24:36"
    assert parse_incident(deleted, TO_UTC, POSTED) == Incident(utc(17, 24, 36), deleted, {5: "BOR"}, 1, True)
    no_offence = parse_incident(
        "TURN 6 INCIDENT INVOLVING CARS 87 (BEA) AND 55 (SAI) NOTED (14:44:23)", TO_UTC, POSTED
    )
    assert no_offence is not None and no_offence.cars == {87: "BEA", 55: "SAI"}
    assert parse_incident("WAVED BLUE FLAG FOR CAR 11 (PER) TIMED AT 14:26:52", TO_UTC, POSTED) is None
    assert (
        parse_incident(
            "FIA STEWARDS: TURN 12 INCIDENT INVOLVING CARS 16 (LEC) AND 30 (LAW) WILL BE …", TO_UTC, POSTED
        )
        is None
    )


def test_match_prefers_cars_then_turn_then_kind_then_time() -> None:
    def inc(cars: dict[int, str], turn: int | None, at: dt.datetime, deleted: bool = False) -> Incident:
        return Incident(at, "m", cars, turn, deleted)

    both = inc({16: "LEC", 30: "LAW"}, 12, utc(18, 36, 34))
    lec_only = inc({16: "LEC"}, 12, utc(18, 36, 0))
    other_turn = inc({16: "LEC", 30: "LAW"}, 1, utc(18, 36, 10))
    assert match([lec_only, other_turn, both], [16, 30], SP79, TO_UTC) is both
    assert match([lec_only], [30, 16], SP79, TO_UTC) is None  # must involve the decision's own car
    assert match([both], [], SP79, TO_UTC) is None

    tl = "**Time** 14:30 **Fact** Car 5 exceeded track limits **Infringement**"
    early, late = inc({5: "BOR"}, 1, utc(17, 24, 36), True), inc({5: "BOR"}, 1, utc(17, 31, 0), True)
    noted = inc({5: "BOR"}, None, utc(17, 30, 0))
    assert match([early, noted, late], [5], tl, TO_UTC) is late  # deleted lap, then nearest to 14:30 local


def test_match_prefers_the_offence_named_in_the_title() -> None:
    text = "**Time** 15:00 **Fact** Car 87 was released unsafely into the path of Car 55 **Infringement**"
    turn6 = Incident(utc(17, 44, 23), "TURN 6 INCIDENT INVOLVING CARS 87 (BEA) AND 55 (SAI) NOTED (14:44:23)",
                     {87: "BEA", 55: "SAI"}, 6, False)  # fmt: skip
    release = Incident(utc(17, 59, 59), "INCIDENT INVOLVING CAR 87 (BEA) NOTED - UNSAFE RELEASE (14:59:59)",
                       {87: "BEA"}, None, False)  # fmt: skip
    assert match([turn6, release], [87, 55], text, TO_UTC, "Infringement - Car 87 - Unsafe release") is release


def test_match_uses_the_incident_time_not_the_header_time() -> None:
    header_then_body = (
        "**Date** **Time** 18:12 ... **No / Driver** 87 **Time** 15:25 **Session** Race **Fact** Car 87"
    )
    far = Incident(utc(17, 44, 23), "TURN 6 INCIDENT INVOLVING CARS 87 (BEA) AND 55 (SAI) NOTED (14:44:23)",
                   {87: "BEA", 55: "SAI"}, 6, False)  # fmt: skip
    assert match([far], [87], header_then_body, TO_UTC, "Infringement - Car 87 - Unsafe release") is None
    near = Incident(utc(18, 25, 40), "m", {87: "BEA"}, None, False)
    assert match([far, near], [87], header_then_body, TO_UTC) is near


def test_a_deleted_lap_only_matches_a_track_limits_decision() -> None:
    text = "**Time** 14:24 **Fact** Car 5 and Car 55 made contact **Infringement**"
    deleted = Incident(utc(17, 24, 36), "CAR 5 (BOR) TIME 1:28.993 DELETED - TRACK LIMITS AT TURN 1 LAP 15 14:24:36",
                       {5: "BOR"}, 1, True)  # fmt: skip
    assert match([deleted], [5, 55], text, TO_UTC, "Decision - Car 5 - Alleged incident with car 55") is None


def test_untimed_message_uses_when_it_was_posted() -> None:
    msg = "TURN 3 INCIDENT INVOLVING CARS 31 (OCO) AND 10 (GAS) NOTED"
    assert parse_incident(msg, TO_UTC, POSTED) == Incident(
        POSTED, msg, {31: "OCO", 10: "GAS"}, 3, False, exact=False
    )
    assert stated_time(SP79, TO_UTC) == utc(18, 36)
    assert stated_time("no time here", TO_UTC) is None


def test_closest_approach() -> None:
    def pos(sec: float, x: int) -> dict[str, object]:
        return {"date": (utc(18, 36) + dt.timedelta(seconds=sec)).isoformat(), "x": x, "y": 0}

    a = [pos(0, 0), pos(0.27, 100), pos(0.54, 200)]
    b = [pos(0.01, 300), pos(0.28, 120), pos(0.55, 500), pos(5, 200)]
    assert closest_approach(a, b) == utc(18, 36) + dt.timedelta(seconds=0.27)
    assert closest_approach(a, []) is None
