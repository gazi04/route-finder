"""Tests for the haversine distance."""

import math

import pytest

from kosovo_route_finder.config import EARTH_RADIUS_KM
from kosovo_route_finder.geo import haversine_km


def test_same_point_is_zero() -> None:
    assert haversine_km(42.663, 21.164, 42.663, 21.164) == 0.0


def test_symmetric() -> None:
    d1 = haversine_km(42.663, 21.164, 42.213, 20.739)
    d2 = haversine_km(42.213, 20.739, 42.663, 21.164)
    assert d1 == pytest.approx(d2)


def test_one_degree_on_equator() -> None:
    assert haversine_km(0, 0, 0, 1) == pytest.approx(2 * math.pi * EARTH_RADIUS_KM / 360)


def test_pole_to_equator_is_quarter_circumference() -> None:
    assert haversine_km(90, 0, 0, 0) == pytest.approx(math.pi * EARTH_RADIUS_KM / 2)


def test_antipodes_do_not_crash() -> None:
    assert haversine_km(0, 0, 0, 180) == pytest.approx(math.pi * EARTH_RADIUS_KM)


def test_prishtine_prizren_plausible() -> None:
    # Straight line between the two city centres is roughly 61 km.
    assert 55 < haversine_km(42.663, 21.164, 42.213, 20.739) < 67
