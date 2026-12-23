"""The map figure, checked on its dict form (no rendering)."""

import math
from collections.abc import Sequence
from typing import Any

import pytest

from kosovo_route_finder.config import ALGORITHM_COLORS, CLOSED_COLOR, TRAFFIC_COLORS
from kosovo_route_finder.enums import CostMode, Scenario, Status, TrafficLevel
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.mapdata import Shape, load_border, load_road_geometry, road_shape
from kosovo_route_finder.search import run_search
from kosovo_route_finder.viz import MAP_SCALE_RATIO, TRAFFIC_NAMES, build_map

GEOMETRY = load_road_geometry()
BORDER = load_border()
LINE_TRACES = {"Roads", *TRAFFIC_NAMES.values()}


def _fig(network: RoadNetwork, **kwargs: Any) -> dict[str, Any]:
    args: dict[str, Any] = {"mode": CostMode.DISTANCE, "scenario": Scenario.NORMAL} | kwargs
    geometry = args.pop("geometry", GEOMETRY)
    border = args.pop("border", BORDER)
    return build_map(network, geometry, border, **args).to_dict()


def _traces(fig: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {t["name"]: t for t in fig["data"]}


def _contains(xs: Sequence[float | None], shape: Shape) -> bool:
    """Whether ``shape``'s x values appear as one run inside a batched trace."""
    run = [p[0] for p in shape]
    xs = list(xs)
    return any(xs[i : i + len(run)] == run for i in range(len(xs) - len(run) + 1))


def _trace_of(fig: dict[str, Any], shape: Shape) -> list[str]:
    return [t["name"] for t in fig["data"] if t["name"] in LINE_TRACES and _contains(t["x"], shape)]


# --- layout and base layers -----------------------------------------------------------------------
def test_distance_mode_layers(network: RoadNetwork) -> None:
    assert [t["name"] for t in _fig(network)["data"]] == ["Border", "Roads", "Road info", "Cities"]


def test_equal_km_on_both_axes(network: RoadNetwork) -> None:
    yaxis = _fig(network)["layout"]["yaxis"]
    assert yaxis["scaleanchor"] == "x"
    assert yaxis["scaleratio"] == pytest.approx(1 / math.cos(math.radians(42.6)))
    assert yaxis["scaleratio"] == MAP_SCALE_RATIO
    assert yaxis["visible"] is False


def test_every_road_is_drawn_once_with_one_hover_point(network: RoadNetwork) -> None:
    fig = _fig(network)
    for road in network.roads.values():
        assert _trace_of(fig, road_shape(road, GEOMETRY, network.cities)) == ["Roads"], road.id
    assert len(_traces(fig)["Road info"]["x"]) == len(network.roads)


def test_cities_are_labelled(network: RoadNetwork) -> None:
    cities = _traces(_fig(network))["Cities"]
    assert cities["mode"] == "markers+text"
    assert sorted(cities["text"]) == sorted(c.name for c in network.cities.values())


# --- traffic colours ------------------------------------------------------------------------------
def test_no_traffic_draws_plain_roads(network: RoadNetwork) -> None:
    names = [
        t["name"] for t in _fig(network, mode=CostMode.TIME, scenario=Scenario.NO_TRAFFIC)["data"]
    ]
    assert "Roads" in names
    assert not set(TRAFFIC_NAMES.values()) & set(names)


def test_time_mode_colours_roads_by_traffic(network: RoadNetwork) -> None:
    fig = _fig(network, mode=CostMode.TIME, scenario=Scenario.NORMAL)
    traces = _traces(fig)
    assert "Roads" not in traces
    for level in TrafficLevel:
        if TRAFFIC_NAMES[level] in traces:
            assert traces[TRAFFIC_NAMES[level]]["line"]["color"] == TRAFFIC_COLORS[level]
    road = network.roads["prishtine-obiliq-1"]
    shape = road_shape(road, GEOMETRY, network.cities)
    assert _trace_of(fig, shape) == [TRAFFIC_NAMES[road.base_traffic]]


def test_rush_hour_raises_a_prishtine_road_one_level(network: RoadNetwork) -> None:
    """Prishtinë is a big city, so its medium road becomes high at rush hour (spec §5.2)."""
    road = network.roads["prishtine-obiliq-1"]
    assert road.base_traffic is TrafficLevel.MEDIUM
    shape = road_shape(road, GEOMETRY, network.cities)
    rush = _fig(network, mode=CostMode.TIME, scenario=Scenario.RUSH_HOUR)
    assert _trace_of(rush, shape) == ["High traffic"]


def test_road_hover_names_the_road_and_its_traffic(network: RoadNetwork) -> None:
    texts = _traces(_fig(network, mode=CostMode.TIME, scenario=Scenario.RUSH_HOUR))["Road info"]
    assert any(
        t.startswith("Prishtinë – Obiliq") and t.endswith("High traffic")
        for t in texts["hovertext"]
    )
    plain = _traces(_fig(network))["Road info"]["hovertext"]
    assert not any("traffic" in t for t in plain)


# --- closures and routes --------------------------------------------------------------------------
def test_closed_road_is_dashed_and_not_drawn_as_open(network: RoadNetwork) -> None:
    road = network.roads["ferizaj-kacanik-1"]
    fig = _fig(network, closed={road.id, "not-a-road"})
    closed = _traces(fig)["Closed"]
    assert closed["line"] == {"color": CLOSED_COLOR, "width": 2, "dash": "dash"}
    shape = road_shape(road, GEOMETRY, network.cities)
    assert _contains(closed["x"], shape)
    assert _trace_of(fig, shape) == []
    assert len(_traces(fig)["Road info"]["x"]) == len(network.roads) - 1


def test_route_follows_the_roads_it_used(network: RoadNetwork) -> None:
    r = run_search(network, "A*", "dragash", "leposaviq", "distance", "normal")
    fig = _fig(network, routes={"A*": r}, start="dragash", goal="leposaviq")
    route = _traces(fig)["A* route"]
    assert route["line"]["color"] == ALGORITHM_COLORS["A*"]
    expected: list[float | None] = []
    for rid in r.path_roads:
        expected += [p[0] for p in road_shape(network.roads[rid], GEOMETRY, network.cities)] + [
            None
        ]
    assert list(route["x"]) == expected


def test_route_draws_the_chosen_parallel_road_only(network: RoadNetwork) -> None:
    """Drenas-Malishevë has two roads: distance mode uses the shorter one (D-023)."""
    r = run_search(network, "A*", "drenas", "malisheve", "distance", "normal")
    [used] = r.path_roads
    other = next(
        x.id for x in network.roads_by_pair[frozenset(("drenas", "malisheve"))] if x.id != used
    )
    route = _traces(_fig(network, routes={"A*": r}))["A* route"]
    assert _contains(route["x"], road_shape(network.roads[used], GEOMETRY, network.cities))
    assert not _contains(route["x"], road_shape(network.roads[other], GEOMETRY, network.cities))


def test_no_route_drawn_when_not_found_or_none(network: RoadNetwork) -> None:
    closed = {x.id for x in network.roads_by_pair[frozenset(("dragash", "prizren"))]}
    r = run_search(network, "BFS", "dragash", "prishtine", "distance", "normal", closed)
    assert r.status is Status.NO_PATH
    for routes in ({"BFS": r}, None):
        names = [t["name"] for t in _fig(network, routes=routes, closed=closed)["data"]]
        assert not any(n.endswith(" route") for n in names)


def test_start_equal_to_goal_draws_no_route_line(network: RoadNetwork) -> None:
    r = run_search(network, "GBFS", "decan", "decan", "distance", "normal")
    assert r.found
    assert r.path_roads == ()
    names = [t["name"] for t in _fig(network, routes={"GBFS": r})["data"]]
    assert "GBFS route" not in names


def test_start_and_goal_markers(network: RoadNetwork) -> None:
    traces = _traces(_fig(network, start="peje", goal="gjilan"))
    for name, cid, symbol in (("Start", "peje", "circle"), ("Destination", "gjilan", "star")):
        city = network.cities[cid]
        assert (list(traces[name]["x"]), list(traces[name]["y"])) == ([city.lon], [city.lat])
        assert traces[name]["marker"]["symbol"] == symbol
        assert traces[name]["showlegend"] is True


# --- missing files -------------------------------------------------------------------------------
def test_builds_without_geometry_or_border(network: RoadNetwork) -> None:
    fig = _fig(network, geometry={}, border=())
    traces = _traces(fig)
    assert "Border" not in traces
    assert len(traces["Roads"]["x"]) == 3 * len(network.roads), "straight lines: 2 points + gap"


def test_all_roads_closed_leaves_only_the_closed_layer(network: RoadNetwork) -> None:
    names = [t["name"] for t in _fig(network, closed=set(network.roads))["data"]]
    assert names == ["Border", "Closed", "Cities"]
