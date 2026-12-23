"""Shared constants that other modules rely on being complete."""

import re

from kosovo_route_finder.algorithms import ALGORITHMS
from kosovo_route_finder.config import (
    ALGORITHM_COLORS,
    CLOSED_COLOR,
    NO_TRAFFIC_COLOR,
    TRAFFIC_COLORS,
)
from kosovo_route_finder.enums import TrafficLevel

HEX = re.compile(r"#[0-9a-f]{6}")


def test_every_algorithm_has_a_colour() -> None:
    assert set(ALGORITHM_COLORS) == set(ALGORITHMS)


def test_algorithm_colours_are_distinct() -> None:
    assert len(set(ALGORITHM_COLORS.values())) == len(ALGORITHM_COLORS)


def test_every_traffic_level_has_a_colour() -> None:
    assert set(TRAFFIC_COLORS) == set(TrafficLevel)


def test_colours_are_hex() -> None:
    colours = [*ALGORITHM_COLORS.values(), *TRAFFIC_COLORS.values(), NO_TRAFFIC_COLOR, CLOSED_COLOR]
    assert all(HEX.fullmatch(c) for c in colours), colours
