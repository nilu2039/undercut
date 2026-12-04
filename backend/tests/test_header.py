"""Header, body, filter and citation tests. Text layouts copied from 2026 Las Vegas GP
documents (page-1 plain text as pymupdf returns it, with non-breaking spaces)."""

from datetime import date, time

import pytest

from undercut.decisions.header import citations, is_decision, parse_body, parse_header

NB = "\xa0"

DECISION_DOC64 = "\n".join(
    [
        "2026 LAS VEGAS GRAND PRIX",
        "19 - 21 November 2026",
        "From",
        f"The{NB}Stewards",
        "To",
        f"The{NB}Team{NB}Manager,",
        f"Oracle{NB}Red{NB}Bull{NB}Racing",
        "Document",
        "64",
        "Date",
        "21 November 2026",
        "Time",
        "23:57",
        "The Stewards, having received a report from the Race Director, summoned (documents 57 & 58)",
        "No / Driver",
        "6 - Isack Hadjar",
        "Competitor",
        "Oracle Red Bull Racing",
        "Time",
        "20:35",
        "Session",
        "Race",
        "Fact",
        "Driving unnecessarily slowly under Safety Car conditions.",
        "Infringement Breach of Article B 5.13.2 of the Formula One Sporting Regulations.",
        "Decision",
        "10 seconds time penalty.",
        "(10 seconds added to elapsed Race time).",
        "Reason",
        "The Stewards heard from the driver of Car 6 (Isack Hadjar).",
        "The Stewards imposed a 10 seconds time penalty.",
        "Competitors are reminded that they have the right to appeal certain decisions of the",
        "Gerd Ennser",
    ]
)

SUMMONS_DOC39 = "\n".join(
    [
        "The team representative are required to report to the Stewards at 21:20",
        "The Stewards",
        "From",
        "The Stewards",
        "To",
        "The Team Manager,",
        "Visa Cash App Racing Bulls F1 Team",
        "Document",
        "39",
        "Date",
        "20 November 2026",
        "Time",
        "20:42",
        "No / Driver",
        "41 - Arvid Lindblad",
        "Reason",
        "Alleged breach of Article B1.6.2a of the FIA F1 Regulations –Unsafe release by Car 41 at 20:29.",
    ]
)

CLASSIFICATION_DOC65 = "\n".join(
    [
        "From",
        "The Stewards",
        "To",
        "All Teams, All Officials",
        "Document",
        "65",
        "Date",
        "22 November 2026",
        "Time",
        "00:20",
        "Title",
        "Final Race Classification",
        "Description Timing Sheet",
    ]
)


def test_header_fields():
    h = parse_header(DECISION_DOC64)
    assert h is not None
    assert (h.sender, h.to, h.doc_number) == ("The Stewards", ["Oracle Red Bull Racing"], 64)
    assert (h.date, h.time, h.title) == (date(2026, 11, 21), time(23, 57), None)


def test_header_to_list_and_title():
    h = parse_header(CLASSIFICATION_DOC65)
    assert h is not None
    assert h.to == ["All Teams", "All Officials"]
    assert h.title == "Final Race Classification"


def test_body_sections_stop_at_boilerplate():
    b = parse_body(DECISION_DOC64)
    assert b.session == "Race"
    assert b.infringement == "Breach of Article B 5.13.2 of the Formula One Sporting Regulations."
    assert b.decision == "10 seconds time penalty. (10 seconds added to elapsed Race time)."
    assert (
        b.reason
        == "The Stewards heard from the driver of Car 6 (Isack Hadjar).\nThe Stewards imposed a 10 seconds time penalty."
    )


def test_driver_car_and_team():
    b = parse_body(DECISION_DOC64)
    assert (b.car_number, b.driver, b.team) == (6, "Isack Hadjar", "Oracle Red Bull Racing")


def test_multi_driver_table_has_no_driver_or_team():
    # deleted-lap-times layout: the labels head table columns, not one driver's values
    text = "No / Driver\nCompetitor\nTime of Day\nLap Time\n1 14 27 Nico Hulkenberg\nAudi Revolut F1 Team\nDecision\nDeleted."
    b = parse_body(text)
    assert (b.car_number, b.driver, b.team) == (None, None, None)


def test_decision_without_reason_stops_at_boilerplate():
    text = "Decision\nDeletion of the lap times shown.\nNote\nCompetitors are reminded that ...\nGerd Ennser"
    assert parse_body(text).decision == "Deletion of the lap times shown."


def test_reasons_alias():
    assert (
        parse_body("Decision\nNo further action.\nReasons\nThe Stewards reviewed.").reason
        == "The Stewards reviewed."
    )


@pytest.mark.parametrize(
    "text, title, expected",
    [
        (DECISION_DOC64, "Infringement - Car 6 - Driving unnecessarily slowly", True),
        (SUMMONS_DOC39, "Summons - Car 41 - Alleged unsafe release", False),
        (CLASSIFICATION_DOC65, "Final Race Classification", False),
        # Decision enclosed as a table: no Decision field, but a decision title.
        (CLASSIFICATION_DOC65, "Infringement - Race Deleted Lap Times", True),
    ],
)
def test_is_decision(text: str, title: str, expected: bool):
    assert is_decision(parse_header(text), parse_body(text), title) is expected


def test_not_from_the_stewards():
    text = CLASSIFICATION_DOC65.replace("The Stewards", "The FIA Formula 1 Race Director")
    assert not is_decision(parse_header(text), parse_body(text), "Infringement - X")


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Breach of Article B 5.13.2 of the Formula One Sporting Regulations.", ["B5.13.2"]),
        ("B1.6.3(a)(iii)", ["B1.6.3a"]),
        ("Breaches of Articles B8.2.2b (read with B8.2.3)", ["B8.2.2b", "B8.2.3"]),
        ("Breach of Appendix L, Chapter IV, Article 2 d) of the FIA ISC.", ["ISC App L Ch IV 2d"]),
        ("App. L, Ch. IV, 2(d)", ["ISC App L Ch IV 2d"]),  # Penalty Guidelines form
        ("in accordance with Article 12.4.1.e of the FIA International Sporting Code.", ["ISC 12.4.1e"]),
        ("Breach of Article 12.2.1.i of the International Sporting Code", ["ISC 12.2.1i"]),
        ("breach of Appendix H, Article 2.5.5 b) of the International Sporting Code.", ["ISC App H 2.5.5b"]),
        ("App. H, 2.5.5(e)", ["ISC App H 2.5.5e"]),  # Penalty Guidelines form
        ("breach of Appendix L, Chapter IV Art 2(d) of the FIA ISC.", ["ISC App L Ch IV 2d"]),
        ("in accordance with Article 15 of the FIA International Sporting Code", []),  # appeal boilerplate
        ("Car 44 in T17 per the F1 Regulations", []),
    ],
)
def test_citations(text: str, expected: list[str]):
    assert citations(text) == expected


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Infringement - Car 6 - Driving unnecessarily slowly", True),
        ("Infringment - Car 14 - Pit Lane Speeding", True),  # FIA typo, Mexico City 2026
        ("(Infringement - Car 41 - Changes to PU Element (Corrected)", True),  # stray bracket
        ("Decision - Car 87 - Permission to start", True),
        ("Summons - Car 41 - Alleged unsafe release", False),
        ("Final Race Classification", False),
    ],
)
def test_decision_title(title: str, expected: bool):
    from undercut.decisions.header import DECISION_TITLE

    assert bool(DECISION_TITLE.match(title)) is expected
