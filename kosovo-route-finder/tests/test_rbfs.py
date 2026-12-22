"""RBFS: optimal like A*, linear memory, re-expansions, and the two fixes (inf loop, cap)."""

import pytest

from checks import assert_valid_result, assert_valid_trace, run
from kosovo_route_finder.algorithms import rbfs
from kosovo_route_finder.enums import CostMode, Event, Scenario, Status
from kosovo_route_finder.graph import RoadNetwork, build_network, make_view
from kosovo_route_finder.heuristics import make_heuristic
from reference import ALL_CONFIGS, CONFIG_IDS, dijkstra
from toy import city, gbfs_trap_network, road


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_optimal_on_all_pairs(
    network: RoadNetwork, ordered_pairs: list[tuple[str, str]], mode: CostMode, scenario: Scenario
) -> None:
    view = make_view(network, mode, scenario)
    best = {s: dijkstra(view, s) for s in view.nodes}
    for start, goal in ordered_pairs:
        r = run("RBFS", view, start, goal, record_trace=False)
        assert r.status is Status.FOUND, (start, goal)
        assert r.path_cost == pytest.approx(best[start][goal]), (start, goal)
        assert_valid_result(view, r)


def test_re_expands_cities(network: RoadNetwork) -> None:
    """RBFS trades memory for time: it forgets subtrees and expands cities again."""
    view = make_view(network, CostMode.TIME, Scenario.RUSH_HOUR)
    r = run("RBFS", view, "kamenice", "decan")
    assert r.re_expansions > 0
    astar = run("A*", view, "kamenice", "decan")
    assert r.nodes_expanded > astar.nodes_expanded
    assert r.path_cost == pytest.approx(astar.path_cost)


def test_backtracks_out_of_gbfs_trap() -> None:
    """Expands A first (lower f), sees f(G via A) = 55 > f_limit 20.5, backtracks, goes via B."""
    view = make_view(gbfs_trap_network(), CostMode.DISTANCE, Scenario.NORMAL)
    r = run("RBFS", view, "s", "g")
    assert r.path == ("s", "b", "g")
    assert [s.event for s in r.trace] == [
        Event.EXPAND,  # S
        Event.EXPAND,  # A
        Event.BACKTRACK,  # A: best f=55.0 > f_limit=20.5
        Event.EXPAND,  # B
        Event.GOAL,
    ]
    assert r.trace[2].note == "Backtrack from A: best f=55.0 > f_limit=20.5"
    # Memory = root + successor lists on the stack: S + [A, B] + [G] = 4.
    assert r.max_memory == 4
    assert_valid_trace(r)


def test_trace(network: RoadNetwork) -> None:
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL)
    r = run("RBFS", view, "dragash", "leposaviq")
    assert_valid_trace(r)
    assert all(s.f is not None and s.g is not None and s.h is not None for s in r.trace)


def test_dead_end_returns_no_path() -> None:
    """The inf fix: without it the root call loops forever, because inf > inf is false."""
    net = build_network(
        [city("a", 42.0, 21.0), city("b", 42.1, 21.0), city("c", 42.2, 21.0)],
        [road("a-b-1", "a", "b", 20.0)],
    )
    view = make_view(net, CostMode.DISTANCE, Scenario.NORMAL)
    r = run("RBFS", view, "a", "c")
    assert r.status is Status.NO_PATH
    assert not r.found
    assert r.nodes_expanded == 2
    assert r.trace[-1].event is Event.BACKTRACK
    assert_valid_result(view, r)


def test_unreachable_goal_hits_expansion_cap(network: RoadNetwork) -> None:
    """With no path RBFS enumerates every simple path; the cap stops it with status 'limit'."""
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL, {"mitrovice-leposaviq-1"})
    h = make_heuristic(view.cities, "leposaviq", view.mode)
    r = rbfs.search(
        view, "prishtine", "leposaviq", view.cost, h, record_trace=False, max_expansions=2_000
    )
    assert r.status is Status.LIMIT
    assert not r.found
    assert r.nodes_expanded == 2_000
    assert_valid_result(view, r)


def test_long_trace_is_truncated(network: RoadNetwork) -> None:
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL, {"mitrovice-leposaviq-1"})
    h = make_heuristic(view.cities, "leposaviq", view.mode)
    r = rbfs.search(view, "prishtine", "leposaviq", view.cost, h, max_expansions=6_000)
    assert r.trace_truncated
    assert len(r.trace) == 5_000
    assert r.nodes_expanded == 6_000


def test_recursion_limit_guard(monkeypatch: pytest.MonkeyPatch, network: RoadNetwork) -> None:
    monkeypatch.setattr(rbfs.sys, "getrecursionlimit", lambda: 50)
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL)
    with pytest.raises(RuntimeError, match="recursion limit"):
        run("RBFS", view, "prishtine", "prizren")
