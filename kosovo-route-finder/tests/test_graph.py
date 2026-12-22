"""Tests for loading the road network and building search views."""

import logging
from collections.abc import Callable
from typing import Any

import pytest

from kosovo_route_finder.config import PLACEHOLDER_FACTOR
from kosovo_route_finder.enums import CostMode, RoadSource, Scenario
from kosovo_route_finder.graph import (
    RoadNetwork,
    build_network,
    make_view,
    placeholder_km,
)
from kosovo_route_finder.traffic import edge_minutes
from reference import ALL_CONFIGS, CONFIG_IDS
from toy import city, parallel_roads_network, road

# --- loading the real data ---------------------------------------------------


def test_real_data_loads(network: RoadNetwork) -> None:
    assert len(network.cities) == 30
    assert len(network.roads_by_pair) == 47, "one or more roads for each of the 47 pairs"
    assert len(network.roads) >= 47
    assert network.cities["prishtine"].name == "Prishtinë"


def test_real_network_is_connected(network: RoadNetwork) -> None:
    assert network.is_connected()


def test_every_road_at_least_straight_line(network: RoadNetwork) -> None:
    for r in network.roads.values():
        assert r.km >= network.straight_km(r.a, r.b), r.id


def test_placeholders_are_flagged(network: RoadNetwork) -> None:
    for r in network.roads.values():
        assert r.km_is_placeholder == (r.source is RoadSource.PLACEHOLDER)


def test_placeholder_warning_logged_once(caplog: pytest.LogCaptureFixture) -> None:
    cities = [city("a", 42.0, 21.0), city("b", 42.1, 21.0), city("c", 42.2, 21.0)]
    roads = [
        road("a-b-1", "a", "b", None),
        road("b-c-1", "b", "c", None),
        road("a-c-1", "a", "c", 30),
    ]
    with caplog.at_level(logging.WARNING, logger="kosovo_route_finder.graph"):
        build_network(cities, roads)
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "2 of 3 roads have no km" in warnings[0].getMessage()


def test_real_data_has_no_placeholders_left(network: RoadNetwork) -> None:
    """Since the OSRM run (2026-12-22, D-035) every road has a real km."""
    assert not any(r.km_is_placeholder for r in network.roads.values())


# --- placeholder km ----------------------------------------------------------


@pytest.mark.parametrize("straight", [0.0, 0.01, 0.04, 0.123, 7.77, 61.3])
def test_placeholder_km_never_below_straight_line(straight: float) -> None:
    km = placeholder_km(straight)
    assert km >= straight * PLACEHOLDER_FACTOR - 1e-9
    assert km >= straight


# --- validation --------------------------------------------------------------

CITIES = [city("a", 42.0, 21.0), city("b", 42.1, 21.0), city("c", 42.2, 21.0)]


def _road_ab(**overrides: Any) -> dict[str, Any]:
    return {**road("a-b-1", "a", "b", 20.0), **overrides}


@pytest.mark.parametrize(
    ("make_inputs", "message"),
    [
        (lambda: ([*CITIES, city("a", 0, 0)], []), "duplicate city id"),
        (lambda: (CITIES, [_road_ab(), _road_ab()]), "duplicate road id"),
        (lambda: (CITIES, [_road_ab(to="zzz")]), "unknown city"),
        (lambda: (CITIES, [_road_ab(to="a")]), "self loop"),
        (lambda: (CITIES, [_road_ab(type="motorway")]), "invalid value 'motorway'"),
        (lambda: (CITIES, [_road_ab(base_traffic="jam")]), "invalid value 'jam'"),
        (lambda: (CITIES, [_road_ab(source="guess")]), "invalid value 'guess'"),
        (lambda: (CITIES, [_road_ab(km=0)]), "km must be positive"),
        (lambda: (CITIES, [_road_ab(km=5.0)]), "shorter than the straight-line"),
        (
            lambda: (CITIES, [_road_ab(id=f"a-b-{n}") for n in range(1, 5)]),
            "more than 3 roads",
        ),
    ],
)
def test_invalid_data_rejected(
    make_inputs: Callable[[], tuple[list[dict[str, Any]], list[dict[str, Any]]]], message: str
) -> None:
    cities, roads = make_inputs()
    with pytest.raises(ValueError, match=message):
        build_network(cities, roads)


def test_three_parallel_roads_allowed() -> None:
    net = build_network(CITIES, [_road_ab(id=f"a-b-{n}") for n in range(1, 4)])
    assert len(net.roads_by_pair[frozenset({"a", "b"})]) == 3


def test_parallel_roads_in_either_direction_share_a_pair() -> None:
    net = build_network(CITIES, [_road_ab(), _road_ab(id="b-a-2", **{"from": "b", "to": "a"})])
    assert len(net.roads_by_pair) == 1


def test_disconnected_network_detected() -> None:
    assert not build_network(CITIES, [_road_ab()]).is_connected()


# --- search views ------------------------------------------------------------


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_view_is_symmetric_and_sorted(
    network: RoadNetwork, mode: CostMode, scenario: Scenario
) -> None:
    view = make_view(network, mode, scenario)
    for u in view.nodes:
        assert list(view.neighbors(u)) == sorted(view.neighbors(u))
        for v in view.neighbors(u):
            assert u in view.neighbors(v)
            assert view.edge(u, v) == view.edge(v, u)
            expected = view.km(u, v) if mode is CostMode.DISTANCE else view.minutes(u, v)
            assert view.cost(u, v) == expected
    assert view.reachable_from("prishtine") == set(network.cities)


def test_distance_mode_minutes_use_normal_traffic(network: RoadNetwork) -> None:
    """D-018. Compared per road: distance and time mode may pick different parallel roads."""
    for scenario in Scenario:
        dist = make_view(network, CostMode.DISTANCE, scenario)
        for u in dist.nodes:
            for v in dist.neighbors(u):
                r = network.roads[dist.road_between(u, v)]
                expected = edge_minutes(r.km, r.type, r.base_traffic, r.endpoints, Scenario.NORMAL)
                assert dist.minutes(u, v) == expected


def test_rush_hour_slows_big_city_roads_only(network: RoadNetwork) -> None:
    normal = make_view(network, CostMode.TIME, Scenario.NORMAL)
    rush = make_view(network, CostMode.TIME, Scenario.RUSH_HOUR)
    # Prishtinë is a big city: its medium roads get slower.
    assert rush.minutes("prishtine", "ferizaj") > normal.minutes("prishtine", "ferizaj")
    # Vushtrri-Obiliq touches no big city: unchanged.
    assert rush.minutes("vushtrri", "obiliq") == normal.minutes("vushtrri", "obiliq")


def test_closing_a_road_returns_new_view_and_keeps_base(network: RoadNetwork) -> None:
    n_roads = len(network.roads)
    before = make_view(network, CostMode.DISTANCE, Scenario.NORMAL)
    closed = make_view(network, CostMode.DISTANCE, Scenario.NORMAL, {"ferizaj-kacanik-1"})
    assert closed is not before
    assert closed.closed == frozenset({"ferizaj-kacanik-1"})
    assert not closed.has_edge("ferizaj", "kacanik")
    assert "kacanik" not in closed.neighbors("ferizaj")
    assert before.has_edge("ferizaj", "kacanik")
    assert "ferizaj-kacanik-1" in network.roads
    assert len(network.roads) == n_roads


def test_closing_a_bridge_disconnects(network: RoadNetwork) -> None:
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL, {"mitrovice-leposaviq-1"})
    assert "leposaviq" not in view.reachable_from("prishtine")
    assert view.neighbors("leposaviq") == ()


def test_unknown_closed_road_rejected(network: RoadNetwork) -> None:
    with pytest.raises(ValueError, match="unknown road id"):
        make_view(network, CostMode.DISTANCE, Scenario.NORMAL, {"nope-1"})


# --- parallel roads (D-023) --------------------------------------------------


@pytest.mark.parametrize(
    ("mode", "scenario", "expected"),
    [
        (CostMode.DISTANCE, Scenario.NORMAL, "ferizaj-kacanik-2"),
        (CostMode.TIME, Scenario.NO_TRAFFIC, "ferizaj-kacanik-2"),
        (CostMode.TIME, Scenario.NORMAL, "ferizaj-kacanik-1"),
        (CostMode.TIME, Scenario.RUSH_HOUR, "ferizaj-kacanik-2"),
    ],
)
def test_parallel_roads_collapse_to_cheapest(
    mode: CostMode, scenario: Scenario, expected: str
) -> None:
    view = make_view(parallel_roads_network(), mode, scenario)
    assert view.road_between("ferizaj", "kacanik") == expected
    assert view.road_between("kacanik", "ferizaj") == expected
    assert view.neighbors("ferizaj") == ("kacanik",)


def test_parallel_roads_respect_closures() -> None:
    net = parallel_roads_network()
    view = make_view(net, CostMode.DISTANCE, Scenario.NORMAL, {"ferizaj-kacanik-2"})
    assert view.road_between("ferizaj", "kacanik") == "ferizaj-kacanik-1"
    view = make_view(net, CostMode.DISTANCE, Scenario.NORMAL, set(net.roads))
    assert not view.has_edge("ferizaj", "kacanik")


def test_parallel_tie_broken_by_road_id() -> None:
    net = build_network(CITIES, [_road_ab(id="a-b-2"), _road_ab(id="a-b-1"), _road_ab(id="a-b-3")])
    view = make_view(net, CostMode.DISTANCE, Scenario.NORMAL)
    assert view.road_between("a", "b") == "a-b-1"
