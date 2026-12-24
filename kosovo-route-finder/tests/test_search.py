"""The facade, and behaviour every algorithm must share (IMPLEMENTATION.md step 8)."""

import dataclasses

import pytest

from checks import assert_valid_result, assert_valid_trace, run
from kosovo_route_finder.algorithms import ALGORITHMS
from kosovo_route_finder.config import MAX_TRACE_STEPS
from kosovo_route_finder.enums import CostMode, Event, Scenario, Status
from kosovo_route_finder.graph import RoadNetwork, make_view
from kosovo_route_finder.heuristics import make_heuristic
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_all, run_on_view, run_search
from reference import ALL_CONFIGS, CONFIG_IDS, dijkstra

NAMES = list(ALGORITHMS)

#: Single-neighbour cities and their only neighbour. Closing every road of that pair
#: cuts the city off (there may be parallel roads, e.g. two to Dragash).
CUT_OFF = [("leposaviq", "mitrovice"), ("dragash", "prizren"), ("han_i_elezit", "kacanik")]


def _pair_roads(network: RoadNetwork, a: str, b: str) -> set[str]:
    return {r.id for r in network.roads_by_pair[frozenset((a, b))]}


#: Pairs from different corners of the map, for the slower traced checks.
SAMPLE_PAIRS = [
    ("prishtine", "prizren"),
    ("dragash", "leposaviq"),
    ("kamenice", "decan"),
    ("han_i_elezit", "istog"),
    ("peje", "gjilan"),
]


def _without_runtime(r: SearchResult) -> SearchResult:
    return dataclasses.replace(r, runtime_ms=0.0)


@pytest.mark.parametrize("algorithm", NAMES)
@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_start_equals_goal(
    network: RoadNetwork, algorithm: str, mode: CostMode, scenario: Scenario
) -> None:
    r = run_search(network, algorithm, "ferizaj", "ferizaj", mode, scenario)
    assert r.status is Status.FOUND
    assert r.path == ("ferizaj",)
    assert r.path_roads == ()
    assert (r.path_cost, r.path_km, r.path_minutes) == (0, 0, 0)
    assert r.nodes_expanded == 0
    assert [s.event for s in r.trace] == [Event.GOAL]
    assert r.trace[0].current == "ferizaj"


@pytest.mark.parametrize("algorithm", NAMES)
@pytest.mark.parametrize(("city", "neighbour"), CUT_OFF, ids=[c for c, _ in CUT_OFF])
def test_leaving_a_cut_off_city_finds_no_path(
    network: RoadNetwork, algorithm: str, city: str, neighbour: str
) -> None:
    """From a city with no open road, every algorithm proves there is no path."""
    closed = _pair_roads(network, city, neighbour)
    r = run_search(
        network, algorithm, city, "prishtine", CostMode.DISTANCE, Scenario.NORMAL, closed
    )
    assert r.status is Status.NO_PATH
    assert not r.found
    assert r.nodes_expanded == 1
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL, closed)
    assert_valid_result(view, r)
    assert_valid_trace(r)


@pytest.mark.parametrize("algorithm", NAMES)
def test_reaching_a_cut_off_city_is_not_found(network: RoadNetwork, algorithm: str) -> None:
    """BFS, GBFS and A* exhaust the 29 reachable cities; RBFS stops at its cap (D-031)."""
    closed = {"mitrovice-leposaviq-1"}
    r = run_search(
        network,
        algorithm,
        "prishtine",
        "leposaviq",
        CostMode.DISTANCE,
        Scenario.NORMAL,
        closed,
        record_trace=False,
    )
    assert not r.found
    if algorithm == "RBFS":
        assert r.status is Status.LIMIT
    else:
        assert r.status is Status.NO_PATH
        assert r.unique_nodes_expanded == len(network.cities) - 1
    assert_valid_result(make_view(network, CostMode.DISTANCE, Scenario.NORMAL, closed), r)


@pytest.mark.parametrize("algorithm", ["A*", "RBFS"])
@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_closure_reroutes_optimally(
    network: RoadNetwork, algorithm: str, mode: CostMode, scenario: Scenario
) -> None:
    """Closing the direct Prishtinë-Ferizaj road gives a detour that is still optimal."""
    closed = {"prishtine-ferizaj-1"}
    open_r = run_search(network, algorithm, "prishtine", "ferizaj", mode, scenario)
    r = run_search(network, algorithm, "prishtine", "ferizaj", mode, scenario, closed)
    view = make_view(network, mode, scenario, closed)
    assert r.found
    assert "prishtine-ferizaj-1" not in r.path_roads
    assert r.path_cost >= open_r.path_cost
    assert r.path_cost == pytest.approx(dijkstra(view, "prishtine")["ferizaj"])
    assert_valid_result(view, r)


@pytest.mark.parametrize("algorithm", NAMES)
@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_deterministic(
    network: RoadNetwork, algorithm: str, mode: CostMode, scenario: Scenario
) -> None:
    """Same input, same result: path, roads, counters and the whole trace (D-013)."""
    for start, goal in SAMPLE_PAIRS:
        a = run_search(network, algorithm, start, goal, mode, scenario)
        b = run_search(network, algorithm, start, goal, mode, scenario)
        assert _without_runtime(a) == _without_runtime(b), (start, goal)


@pytest.mark.parametrize("algorithm", NAMES)
@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_invariants_with_trace(
    network: RoadNetwork, algorithm: str, mode: CostMode, scenario: Scenario
) -> None:
    view = make_view(network, mode, scenario)
    for start, goal in SAMPLE_PAIRS:
        r = run_search(network, algorithm, start, goal, mode, scenario)
        assert r.found, (start, goal)
        assert (r.algorithm, r.start, r.goal, r.mode, r.scenario) == (
            algorithm,
            start,
            goal,
            mode,
            scenario,
        )
        assert_valid_result(view, r)
        if r.trace_truncated:  # only RBFS in time mode gets this long (CLAUDE.md)
            assert algorithm == "RBFS"
            assert len(r.trace) == MAX_TRACE_STEPS  # expansions + backtracks (D-015)
        else:
            assert_valid_trace(r)


@pytest.mark.parametrize("algorithm", NAMES)
def test_facade_matches_direct_call(network: RoadNetwork, algorithm: str) -> None:
    """The facade wires cost and h exactly like ``checks.run`` (cost_fn=view.cost)."""
    view = make_view(network, CostMode.TIME, Scenario.RUSH_HOUR, {"prishtine-ferizaj-1"})
    direct = run(algorithm, view, "kamenice", "decan")
    via = run_search(
        network, algorithm, "kamenice", "decan", "time", "rush_hour", ["prishtine-ferizaj-1"]
    )
    assert _without_runtime(via) == _without_runtime(direct)


def test_distance_mode_minutes_assume_normal_traffic(network: RoadNetwork) -> None:
    """D-018: the scenario does not change anything in distance mode."""
    normal = run_search(network, "A*", "prishtine", "prizren", "distance", "normal")
    for scenario in (Scenario.NO_TRAFFIC, Scenario.RUSH_HOUR):
        r = run_search(network, "A*", "prishtine", "prizren", "distance", scenario)
        assert r.scenario is scenario
        assert (r.path, r.path_km, r.path_minutes) == (
            normal.path,
            normal.path_km,
            normal.path_minutes,
        )


def test_string_values_are_accepted(network: RoadNetwork) -> None:
    by_str = run_search(network, "GBFS", "peje", "gjilan", "time", "rush_hour")
    by_enum = run_search(network, "GBFS", "peje", "gjilan", CostMode.TIME, Scenario.RUSH_HOUR)
    assert by_str.mode is CostMode.TIME
    assert by_str.scenario is Scenario.RUSH_HOUR
    assert _without_runtime(by_str) == _without_runtime(by_enum)


@pytest.mark.parametrize(
    ("algorithm", "start", "goal", "mode", "scenario", "closed", "message"),
    [
        ("DFS", "prishtine", "prizren", "distance", "normal", (), "unknown algorithm 'DFS'"),
        ("astar", "prishtine", "prizren", "distance", "normal", (), "unknown algorithm"),
        ("A*", "beograd", "prizren", "distance", "normal", (), "unknown start city 'beograd'"),
        ("A*", "prishtine", "Prizren", "distance", "normal", (), "unknown goal city 'Prizren'"),
        ("A*", "prishtine", "prizren", "speed", "normal", (), "speed"),
        ("A*", "prishtine", "prizren", "distance", "night", (), "night"),
        ("A*", "prishtine", "prizren", "distance", "normal", ("x-y-9",), "unknown road id"),
    ],
    ids=["algorithm", "algorithm-case", "start", "goal", "mode", "scenario", "closed"],
)
def test_bad_input_raises_value_error(
    network: RoadNetwork,
    algorithm: str,
    start: str,
    goal: str,
    mode: str,
    scenario: str,
    closed: tuple[str, ...],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        run_search(network, algorithm, start, goal, mode, scenario, closed)


def test_run_all_runs_every_algorithm_on_one_view(network: RoadNetwork) -> None:
    closed = {"prishtine-ferizaj-1"}
    results = run_all(network, "kamenice", "decan", "time", "normal", closed)
    assert list(results) == NAMES
    for name, r in results.items():
        single = run_search(network, name, "kamenice", "decan", "time", "normal", closed)
        assert _without_runtime(r) == _without_runtime(single)


def test_run_all_rejects_bad_input(network: RoadNetwork) -> None:
    with pytest.raises(ValueError, match="unknown goal city"):
        run_all(network, "prishtine", "nowhere", "distance", "normal")


@pytest.mark.parametrize("algorithm", NAMES)
@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_shared_view_gives_the_same_results(
    network: RoadNetwork, algorithm: str, mode: CostMode, scenario: Scenario
) -> None:
    """One view for many searches, with or without a ready heuristic, equals ``run_search``."""
    view = make_view(network, mode, scenario)
    for start, goal in SAMPLE_PAIRS:
        expected = _without_runtime(run_search(network, algorithm, start, goal, mode, scenario))
        h = make_heuristic(view.cities, goal, mode)
        for r in (
            run_on_view(view, algorithm, start, goal),
            run_on_view(view, algorithm, start, goal, h),
        ):
            assert _without_runtime(r) == expected
    untraced = run_on_view(view, algorithm, *SAMPLE_PAIRS[0], record_trace=False)
    assert untraced.trace == ()


@pytest.mark.parametrize(
    ("algorithm", "start", "goal", "message"),
    [
        ("DFS", "prishtine", "prizren", "unknown algorithm"),
        ("GBFS", "tirane", "prizren", "unknown start"),
        ("GBFS", "prishtine", "tirane", "unknown goal"),
    ],
)
def test_run_on_view_rejects_bad_input(
    network: RoadNetwork, algorithm: str, start: str, goal: str, message: str
) -> None:
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL)
    with pytest.raises(ValueError, match=message):
        run_on_view(view, algorithm, start, goal)
