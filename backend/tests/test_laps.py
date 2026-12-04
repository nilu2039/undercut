from undercut.laps import involved_cars, stated_lap

FACT = "**Time** 16:29 **Session** Race **Fact** Car 31 colided with Car 43 in Turm 2 **Infringement** x"


def test_stated_lap() -> None:
    assert stated_lap("Car 43 exited the Pit Lane on Lap 33 ahead of Car 31", 56) == 33
    assert stated_lap("over 3 laps and with a fast Lap Time", 56) is None  # plural and headers don't count
    assert stated_lap("on lap 70", 56) is None  # not a lap of this race


def test_involved_cars() -> None:
    assert involved_cars(FACT, 31) == [31, 43]
    assert involved_cars("**Fact** Cars 4, 81 and 63 left the track.", None) == [4, 81, 63]
    assert involved_cars("no fact here", None) == []
