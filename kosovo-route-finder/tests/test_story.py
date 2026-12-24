"""Checks that the real data tells the report's story (spec §1 table, §8 example cases).

These are data checks, not code checks: run them with ``pytest -m story``. A failure means the
data (placeholder km, ``base_traffic``, the city pairs) no longer shows a point the report makes;
record it in ``docs/`` (IMPLEMENTATION.md step 9) instead of bending the test.
"""

from collections.abc import Mapping
from itertools import pairwise
from statistics import mean

import pytest

from kosovo_route_finder.compare import comparison_rows, explain_all, explain_one
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.experiments import CONFIGS, pick_cases, run_experiments
from kosovo_route_finder.graph import RoadNetwork, make_view
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_all
from reference import ALL_CONFIGS, CONFIG_IDS

pytestmark = pytest.mark.story

Config = tuple[CostMode, Scenario]
Pair = tuple[str, str]
#: config -> (start, goal) -> algorithm name -> result.
Results = Mapping[Config, Mapping[Pair, Mapping[str, SearchResult]]]

EPS = 1e-9


@pytest.fixture(scope="module")
def results(network: RoadNetwork, ordered_pairs: list[Pair]) -> Results:
    """Every algorithm on every ordered pair in every config, tracing off (a few seconds)."""
    return {
        (mode, scenario): {
            (s, g): run_all(network, s, g, mode, scenario, record_trace=False)
            for s, g in ordered_pairs
        }
        for mode, scenario in ALL_CONFIGS
    }


@pytest.mark.parametrize("config", ALL_CONFIGS, ids=CONFIG_IDS)
def test_gbfs_is_not_optimal_somewhere(results: Results, config: Config) -> None:
    """GBFS ignores g, so on some pairs its route costs more than A*'s."""
    worse = [p for p, r in results[config].items() if r["GBFS"].path_cost > r["A*"].path_cost + EPS]
    assert worse, f"GBFS optimal on every pair in {config}"


@pytest.mark.parametrize("config", ALL_CONFIGS, ids=CONFIG_IDS)
def test_gbfs_expands_fewer_cities_than_astar_on_average(results: Results, config: Config) -> None:
    """The other half of the GBFS story: worse routes, but fast."""
    rows = results[config].values()
    assert mean(r["GBFS"].nodes_expanded for r in rows) < mean(r["A*"].nodes_expanded for r in rows)


def test_rush_hour_changes_astar_route_but_not_gbfs(results: Results) -> None:
    """Rush hour (time mode) moves A* onto another route; GBFS keeps its cities (spec §8)."""
    normal = results[(CostMode.TIME, Scenario.NORMAL)]
    rush = results[(CostMode.TIME, Scenario.RUSH_HOUR)]
    changed = [
        pair
        for pair, r in normal.items()
        if (r["A*"].path, r["A*"].path_roads)
        != (rush[pair]["A*"].path, rush[pair]["A*"].path_roads)
        and r["GBFS"].path == rush[pair]["GBFS"].path
    ]
    assert changed, "rush hour never changes A*'s route"


@pytest.mark.parametrize("config", ALL_CONFIGS, ids=CONFIG_IDS)
def test_rbfs_re_expands_somewhere(results: Results, config: Config) -> None:
    """RBFS forgets subtrees to save memory, so it expands some cities more than once."""
    assert any(r["RBFS"].re_expansions > 0 for r in results[config].values())


@pytest.mark.parametrize("config", ALL_CONFIGS, ids=CONFIG_IDS)
def test_rbfs_uses_less_memory_than_astar_somewhere(results: Results, config: Config) -> None:
    """Linear memory: on some pairs RBFS holds fewer cities than A*.

    Only "somewhere": on a 30-city graph the gap is small and RBFS holds more on some pairs
    (DECISIONS.md, notes for the report).
    """
    assert any(r["RBFS"].max_memory < r["A*"].max_memory for r in results[config].values())


@pytest.mark.parametrize("config", ALL_CONFIGS, ids=CONFIG_IDS)
def test_bfs_route_is_longer_in_km_somewhere(results: Results, config: Config) -> None:
    """Fewest roads is not shortest: BFS's route is longer in km than A*'s on some pair."""
    assert any(r["BFS"].path_km > r["A*"].path_km + EPS for r in results[config].values())


@pytest.mark.parametrize("config", ALL_CONFIGS, ids=CONFIG_IDS)
def test_comparison_reads_well_on_every_pair(
    results: Results, network: RoadNetwork, config: Config
) -> None:
    """No pair gives an odd text: infinities, a zero difference or a negative one."""
    for pair, r in results[config].items():
        shown = [row["Vs optimal"] for row in comparison_rows(r, network.cities)]
        assert shown[1] == shown[2] == "Optimal", f"A* and RBFS on {pair}"
        texts = [*shown, *explain_all(r), *(t for one in r.values() for t in explain_one(one))]
        for text in texts:
            words = text.replace("(", " ").replace("+", " ").split()
            assert not {"inf", "nan", "0.0"} & set(words), (pair, text)
            assert not any(w.startswith("-") for w in words), (pair, text)


def test_report_cases(results: Results, network: RoadNetwork) -> None:
    """All five example cases exist, and no pair fits a case's rule better (searched here again,
    straight from the results)."""
    cases = {c.key: c for c in pick_cases(run_experiments(network, repeats=1), network)}
    assert list(cases) == ["gbfs_worst", "rush_hour", "rbfs_repeats", "bfs_longer", "gbfs_best"]

    distance = results[CONFIGS["distance"]].values()
    normal, rush = results[CONFIGS["time_normal"]], results[CONFIGS["time_rush_hour"]]
    everywhere = [r for config in results.values() for r in config.values()]
    view = make_view(network, *CONFIGS["time_rush_hour"])

    def stay_cost(pair: Pair) -> float:
        return sum(view.cost(a, b) for a, b in pairwise(normal[pair]["A*"].path))

    best = {
        "gbfs_worst": max(100 * (r["GBFS"].path_km / r["A*"].path_km - 1) for r in distance),
        "rush_hour": max(
            stay_cost(pair) - r["A*"].path_cost
            for pair, r in rush.items()
            if r["GBFS"].path == normal[pair]["GBFS"].path
        ),
        "rbfs_repeats": max(r["RBFS"].re_expansions for r in everywhere),
        "bfs_longer": max(
            r["BFS"].path_km - r["A*"].path_km
            for r in distance
            if r["BFS"].path_edges < r["A*"].path_edges
        ),
        "gbfs_best": max(
            r["A*"].nodes_expanded - r["GBFS"].nodes_expanded
            for r in everywhere
            if r["GBFS"].path_cost <= r["A*"].path_cost + EPS
        ),
    }
    assert {key: case.value for key, case in cases.items()} == pytest.approx(best, abs=1e-6)
    worst = cases["gbfs_worst"]
    back = results[CONFIGS["distance"]][worst.goal, worst.start]
    assert back["GBFS"].path_cost == pytest.approx(back["A*"].path_cost), "reverse is optimal"
