"""GBFS: valid but not optimal, and blind to traffic."""

import pytest

from checks import assert_valid_result, assert_valid_trace, run
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork, make_view
from reference import ALL_CONFIGS, CONFIG_IDS, dijkstra
from toy import gbfs_trap_network


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_valid_path_on_all_pairs(
    network: RoadNetwork, ordered_pairs: list[tuple[str, str]], mode: CostMode, scenario: Scenario
) -> None:
    view = make_view(network, mode, scenario)
    best = {s: dijkstra(view, s) for s in view.nodes}
    for start, goal in ordered_pairs:
        r = run("GBFS", view, start, goal, record_trace=False)
        assert r.found
        assert r.re_expansions == 0
        assert r.path_cost >= best[start][goal] - 1e-9  # never better than optimal
        assert_valid_result(view, r)


def test_same_route_in_every_mode_and_scenario(
    network: RoadNetwork, ordered_pairs: list[tuple[str, str]]
) -> None:
    """Documented property: GBFS uses only h, and time h is distance h x a constant."""
    views = [make_view(network, m, s) for m, s in ALL_CONFIGS]
    for start, goal in ordered_pairs:
        paths = {run("GBFS", v, start, goal, record_trace=False).path for v in views}
        assert len(paths) == 1, (start, goal)


def test_not_optimal_on_trap_graph() -> None:
    view = make_view(gbfs_trap_network(), CostMode.DISTANCE, Scenario.NORMAL)
    r = run("GBFS", view, "s", "g")
    assert r.path == ("s", "a", "g")
    assert r.path_km == pytest.approx(55.0)
    assert dijkstra(view, "s")["g"] == pytest.approx(21.5)


def test_trace(network: RoadNetwork) -> None:
    view = make_view(network, CostMode.TIME, Scenario.RUSH_HOUR)
    r = run("GBFS", view, "dragash", "leposaviq")
    assert_valid_trace(r)
    assert all(s.h is not None and s.f is None and s.g is None for s in r.trace)
    assert r.trace[-1].h == 0.0
