"""Tests for traffic scenarios and travel time (spec §5.1-§5.2)."""

import pytest

from kosovo_route_finder.config import MAX_SPEED, SPEEDS
from kosovo_route_finder.enums import RoadType, Scenario, TrafficLevel
from kosovo_route_finder.traffic import edge_minutes, traffic_factor, traffic_level

BIG = ("prishtine", "podujeve")  # touches a big city
SMALL = ("vushtrri", "obiliq")  # touches none

LOW, MEDIUM, HIGH = TrafficLevel.LOW, TrafficLevel.MEDIUM, TrafficLevel.HIGH


def test_speed_table() -> None:
    assert SPEEDS == {RoadType.HIGHWAY: 110.0, RoadType.MAIN: 80.0, RoadType.REGIONAL: 60.0}
    assert MAX_SPEED == 110.0


@pytest.mark.parametrize("base", list(TrafficLevel))
@pytest.mark.parametrize("ends", [BIG, SMALL])
def test_no_traffic_factor_is_one(base: TrafficLevel, ends: tuple[str, str]) -> None:
    assert traffic_level(base, ends, Scenario.NO_TRAFFIC) is None
    assert traffic_factor(base, ends, Scenario.NO_TRAFFIC) == 1.0


@pytest.mark.parametrize(("base", "factor"), [(LOW, 1.0), (MEDIUM, 1.4), (HIGH, 2.0)])
def test_normal_uses_base_level(base: TrafficLevel, factor: float) -> None:
    assert traffic_factor(base, BIG, Scenario.NORMAL) == factor
    assert traffic_factor(base, SMALL, Scenario.NORMAL) == factor


@pytest.mark.parametrize(("base", "bumped"), [(LOW, MEDIUM), (MEDIUM, HIGH), (HIGH, HIGH)])
def test_rush_hour_bumps_big_city_roads(base: TrafficLevel, bumped: TrafficLevel) -> None:
    assert traffic_level(base, BIG, Scenario.RUSH_HOUR) is bumped
    assert traffic_level(base, BIG[::-1], Scenario.RUSH_HOUR) is bumped


@pytest.mark.parametrize("base", list(TrafficLevel))
def test_rush_hour_leaves_other_roads(base: TrafficLevel) -> None:
    assert traffic_level(base, SMALL, Scenario.RUSH_HOUR) is base


def test_factor_never_below_one() -> None:
    for scenario in Scenario:
        for base in TrafficLevel:
            for ends in (BIG, SMALL):
                assert traffic_factor(base, ends, scenario) >= 1.0


def test_edge_minutes_formula() -> None:
    # 55 km of highway at 110 km/h = 30 min; medium traffic x1.4 = 42 min.
    assert edge_minutes(55, RoadType.HIGHWAY, MEDIUM, SMALL, Scenario.NO_TRAFFIC) == 30.0
    assert edge_minutes(55, RoadType.HIGHWAY, MEDIUM, SMALL, Scenario.NORMAL) == pytest.approx(42)
    # Rush hour near a big city: medium -> high, x2.0 = 60 min.
    assert edge_minutes(55, RoadType.HIGHWAY, MEDIUM, BIG, Scenario.RUSH_HOUR) == pytest.approx(60)
