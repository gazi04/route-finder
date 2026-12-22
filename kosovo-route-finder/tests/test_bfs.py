"""BFS: fewest roads, valid results, no re-expansions."""

import pytest

from checks import assert_valid_result, assert_valid_trace, run
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork, make_view
from reference import ALL_CONFIGS, CONFIG_IDS, hop_counts


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_fewest_roads_on_all_pairs(
    network: RoadNetwork, ordered_pairs: list[tuple[str, str]], mode: CostMode, scenario: Scenario
) -> None:
    view = make_view(network, mode, scenario)
    hops = {s: hop_counts(view, s) for s in view.nodes}
    for start, goal in ordered_pairs:
        r = run("BFS", view, start, goal, record_trace=False)
        assert r.found
        assert r.path_edges == hops[start][goal], (start, goal)
        assert r.re_expansions == 0
        assert_valid_result(view, r)


def test_trace(network: RoadNetwork) -> None:
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL)
    r = run("BFS", view, "dragash", "leposaviq")
    assert_valid_trace(r)
    assert all(s.f is None and s.g is None and s.h is None for s in r.trace)
    assert r.trace[0].current == "dragash"


def test_route_ignores_cost_mode(network: RoadNetwork) -> None:
    paths = {
        run("BFS", make_view(network, m, s), "peje", "gjilan", record_trace=False).path
        for m, s in ALL_CONFIGS
    }
    assert len(paths) == 1
