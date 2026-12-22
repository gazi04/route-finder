"""A*: optimal on every pair in every mode and scenario."""

import pytest

from checks import assert_valid_result, assert_valid_trace, run
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork, make_view
from reference import ALL_CONFIGS, CONFIG_IDS, dijkstra
from toy import gbfs_trap_network, parallel_roads_network


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_optimal_on_all_pairs(
    network: RoadNetwork, ordered_pairs: list[tuple[str, str]], mode: CostMode, scenario: Scenario
) -> None:
    view = make_view(network, mode, scenario)
    best = {s: dijkstra(view, s) for s in view.nodes}
    for start, goal in ordered_pairs:
        r = run("A*", view, start, goal, record_trace=False)
        assert r.found
        assert r.path_cost == pytest.approx(best[start][goal]), (start, goal)
        assert r.re_expansions == 0
        assert_valid_result(view, r)


def test_optimal_on_trap_graph() -> None:
    view = make_view(gbfs_trap_network(), CostMode.DISTANCE, Scenario.NORMAL)
    r = run("A*", view, "s", "g")
    assert r.path == ("s", "b", "g")
    assert r.path_km == pytest.approx(21.5)


@pytest.mark.parametrize(
    ("scenario", "road"),
    [
        (Scenario.NO_TRAFFIC, "ferizaj-kacanik-2"),
        (Scenario.NORMAL, "ferizaj-kacanik-1"),
        (Scenario.RUSH_HOUR, "ferizaj-kacanik-2"),
    ],
)
def test_picks_cheapest_parallel_road(scenario: Scenario, road: str) -> None:
    view = make_view(parallel_roads_network(), CostMode.TIME, scenario)
    assert run("A*", view, "ferizaj", "kacanik").path_roads == (road,)


def test_trace_values(network: RoadNetwork) -> None:
    view = make_view(network, CostMode.TIME, Scenario.NORMAL)
    r = run("A*", view, "dragash", "leposaviq")
    assert_valid_trace(r)
    fs: list[float] = []
    for s in r.trace:
        assert s.f is not None
        assert s.g is not None
        assert s.h is not None
        assert s.f == pytest.approx(s.g + s.h)
        fs.append(s.f)
    assert fs == sorted(fs)  # consistent h: f never decreases along expansions
    assert r.trace[-1].g == pytest.approx(r.path_cost)
