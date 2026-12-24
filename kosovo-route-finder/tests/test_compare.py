"""Comparison of the four algorithms: costs, table and explanations."""

import dataclasses
import math
from collections.abc import Callable, Mapping
from typing import Any

import pytest

from kosovo_route_finder.algorithms import ALGORITHMS
from kosovo_route_finder.compare import (
    comparison_rows,
    explain_all,
    explain_one,
    is_optimal,
    optimal_cost,
    style_table,
)
from kosovo_route_finder.config import OPTIMAL_COLOR
from kosovo_route_finder.display import ALGORITHM_ORDER, route_text
from kosovo_route_finder.enums import Status
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_all

Results = Mapping[str, SearchResult]


def _all(network: RoadNetwork, start: str, goal: str, mode: str = "distance") -> Results:
    return run_all(network, start, goal, mode, "normal", record_trace=False)


def _cut_off(network: RoadNetwork, start: str, goal: str, *pair: str) -> Results:
    closed = {road.id for road in network.roads_by_pair[frozenset(pair)]}
    return run_all(network, start, goal, "time", "normal", closed, record_trace=False)


def _find(
    network: RoadNetwork,
    pairs: list[tuple[str, str]],
    wanted: Callable[[Results], bool],
    mode: str = "distance",
) -> Results:
    """The first pair whose results look as wanted; pairs are never hard-coded (D-036)."""
    return next(r for s, g in pairs if wanted(r := _all(network, s, g, mode)))


def _edit(results: Results, name: str, **changes: Any) -> Results:
    return {**results, name: dataclasses.replace(results[name], **changes)}


@pytest.fixture
def base(network: RoadNetwork) -> Results:
    return _all(network, "prishtine", "prizren")


# --- costs ----------------------------------------------------------------------------------------
def test_optimal_cost_is_astars(base: Results) -> None:
    best = optimal_cost(base)
    assert best == base["A*"].path_cost
    assert is_optimal(base["RBFS"], best)
    noise = dataclasses.replace(base["A*"], path_cost=base["A*"].path_cost * (1 + 1e-14))
    assert is_optimal(noise, best)


def test_nothing_is_optimal_without_a_route(network: RoadNetwork) -> None:
    results = _cut_off(network, "dragash", "prishtine", "dragash", "prizren")
    assert optimal_cost(results) is None
    assert not any(is_optimal(r, None) for r in results.values())


# --- table ----------------------------------------------------------------------------------------
def test_rows_match_the_results(network: RoadNetwork, base: Results) -> None:
    rows = comparison_rows(base, network.cities)
    assert [row["Algorithm"] for row in rows] == list(ALGORITHM_ORDER)
    for row in rows:
        r = base[row["Algorithm"]]
        assert row["Route"] == route_text(r, network.cities)
        assert row["Distance (km)"] == r.path_km
        assert row["Time (min, normal traffic)"] == r.path_minutes
        assert row["Cities expanded"] == r.nodes_expanded
        assert row["Re-expanded"] == r.re_expansions
        assert row["Max memory"] == r.max_memory
        assert row["Runtime (ms)"] == r.runtime_ms


def test_time_mode_column_name(network: RoadNetwork) -> None:
    [row, *_] = comparison_rows(_all(network, "peje", "gjilan", "time"), network.cities)
    assert "Time (min)" in row


@pytest.mark.parametrize(
    ("extra", "expected"),
    [(0.0, "Optimal"), (10.0, "+10.0 km (+10.0%)"), (0.02, "+<0.1 km (+<0.1%)")],
)
def test_vs_optimal(network: RoadNetwork, base: Results, extra: float, expected: str) -> None:
    results = _edit(_edit(base, "A*", path_cost=100.0), "GBFS", path_cost=100.0 + extra)
    assert comparison_rows(results, network.cities)[0]["Vs optimal"] == expected


def test_rows_without_a_route(network: RoadNetwork) -> None:
    results = _cut_off(network, "prishtine", "leposaviq", "leposaviq", "mitrovice")
    rows = comparison_rows(results, network.cities)
    shown = {row["Algorithm"]: row["Vs optimal"] for row in rows}
    assert shown == {n: "No route" for n in ALGORITHM_ORDER} | {"RBFS": "Stopped at limit"}
    assert all(row["Route"] is row["Distance (km)"] is row["Time (min)"] is None for row in rows)


def test_table_style(network: RoadNetwork, base: Results) -> None:
    results = _edit(base, "GBFS", path_cost=base["A*"].path_cost + 5, runtime_ms=0.034)
    html = style_table(comparison_rows(results, network.cities)).to_html()
    optimal = sum(is_optimal(r, optimal_cost(results)) for r in results.values())
    assert 0 < optimal < len(results)
    columns = len(comparison_rows(results, network.cities)[0])
    # Styler lists every highlighted cell in one CSS rule.
    [rule] = [part for part in html.split("}") if OPTIMAL_COLOR in part]
    assert rule.count("#T_") == optimal * columns
    assert f">{results['A*'].path_km:.1f}<" in html
    assert ">0.03<" in html


def test_table_shows_a_dash_for_missing_values(network: RoadNetwork) -> None:
    results = _cut_off(network, "dragash", "prishtine", "dragash", "prizren")
    html = style_table(comparison_rows(results, network.cities)).to_html()
    assert html.count(">–<") == 3 * len(ALGORITHMS), "route, km and minutes"
    assert OPTIMAL_COLOR not in html
    assert "nan" not in html
    assert "None" not in html


# --- explanations: all four -----------------------------------------------------------------------
def test_explain_gbfs_worse_and_faster(
    network: RoadNetwork, ordered_pairs: list[tuple[str, str]]
) -> None:
    results = _find(
        network,
        ordered_pairs,
        lambda r: (
            r["GBFS"].path_km > r["A*"].path_km + 1
            and r["A*"].nodes_expanded > r["GBFS"].nodes_expanded + 1
        ),
    )
    gbfs, astar = results["GBFS"], results["A*"]
    diff = gbfs.path_cost - astar.path_cost
    assert explain_all(results)[0] == (
        f"GBFS's route is {diff:.1f} km ({100 * diff / astar.path_cost:.1f}%) longer than A*'s "
        f"optimal one. It expanded {astar.nodes_expanded - gbfs.nodes_expanded} fewer cities than "
        f"A* ({gbfs.nodes_expanded} vs {astar.nodes_expanded})."
    )


def test_explain_gbfs_optimal(base: Results) -> None:
    results = _edit(base, "GBFS", path_cost=base["A*"].path_cost)
    assert explain_all(results)[0].startswith("GBFS found an optimal route this time")


@pytest.mark.parametrize(
    ("gbfs", "expected"),
    [
        (7, "as many cities as A* (7)."),
        (6, "1 fewer city than A* (6 vs 7)."),
        (9, "2 more cities than A* (9 vs 7)."),
    ],
)
def test_explain_compares_expansions(base: Results, gbfs: int, expected: str) -> None:
    results = _edit(_edit(base, "A*", nodes_expanded=7), "GBFS", nodes_expanded=gbfs)
    assert explain_all(results)[0].endswith(f"It expanded {expected}")


def test_explain_rbfs(base: Results) -> None:
    changes = {"nodes_expanded": 1200, "unique_nodes_expanded": 20, "max_memory": 12}
    results = _edit(_edit(base, "A*", max_memory=15), "RBFS", **changes)
    assert explain_all(results)[1] == (
        "RBFS found a route as good as A*'s. It expanded 1,200 cities, 1,180 of them repeats, and "
        "held 3 fewer cities in memory than A* (12 vs 15)."
    )


def test_explain_rbfs_limit_although_a_route_exists(base: Results) -> None:
    results = _edit(base, "RBFS", status=Status.LIMIT, path=(), path_cost=math.inf)
    assert "before it found a route" in explain_all(results)[1]


def test_explain_bfs(base: Results) -> None:
    best = base["A*"].path_cost
    same = _edit(base, "BFS", path_cost=best, path=("prishtine", "prizren"))
    assert explain_all(same)[2] == ("BFS took the fewest roads (1), and here that is also optimal.")
    worse = _edit(base, "BFS", path_cost=best * 1.5)
    assert f"but its route is {best / 2:.1f} km (50.0%) longer than" in explain_all(worse)[2]


def test_explain_traffic_only_in_time_mode(
    network: RoadNetwork, base: Results, ordered_pairs: list[tuple[str, str]]
) -> None:
    assert len(explain_all(base)) == 3
    slower = _find(
        network, ordered_pairs, lambda r: not is_optimal(r["GBFS"], optimal_cost(r)), "time"
    )
    points = explain_all(slower)
    assert len(points) == 4
    assert "slower than A*'s" in points[0]
    assert points[3].startswith("GBFS ignores traffic")


def test_explain_no_route(network: RoadNetwork) -> None:
    goal_cut = explain_all(_cut_off(network, "prishtine", "leposaviq", "leposaviq", "mitrovice"))
    assert "every city they could reach (29 cities)" in goal_cut[0]
    assert "can't prove that no route exists" in goal_cut[1]
    start_cut = explain_all(_cut_off(network, "dragash", "prishtine", "dragash", "prizren"))
    assert start_cut[1] == "RBFS proved it too, after expanding 1 city."


# --- explanations: one ----------------------------------------------------------------------------
@pytest.mark.parametrize("algorithm", ALGORITHM_ORDER)
def test_explain_one(base: Results, algorithm: str) -> None:
    result = base[algorithm]
    method, work, more = explain_one(result)
    assert method.startswith(f"{algorithm} ")
    assert work.startswith(f"It expanded {result.nodes_expanded} cities")
    assert ("repeats" in work) == (result.re_expansions > 0)
    assert ("always optimal" in work) == (algorithm in ("A*", "RBFS"))
    assert "All" in more


def test_explain_one_without_a_route(network: RoadNetwork) -> None:
    results = _cut_off(network, "dragash", "prishtine", "dragash", "prizren")
    assert "It expanded 1 city without finding a route." in explain_one(results["GBFS"])[1]
