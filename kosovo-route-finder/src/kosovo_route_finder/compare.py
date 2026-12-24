"""Comparison of the algorithms on one query: table rows, table style and explanations (Phase 5).

Pure functions with no Streamlit import. ``results`` maps algorithm name -> result of the same
query, for all four algorithms. A* is the reference: with an admissible h its route is optimal.
"""

import math
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

import pandas as pd
from pandas.io.formats.style import Styler

from kosovo_route_finder.config import OPTIMAL_COLOR, RBFS_MAX_EXPANSIONS
from kosovo_route_finder.display import ALGORITHM_ORDER, NO_VALUE, route_text
from kosovo_route_finder.enums import CostMode, Status
from kosovo_route_finder.graph import City
from kosovo_route_finder.result import SearchResult

VS_OPTIMAL = "Vs optimal"
OPTIMAL = "Optimal"

#: How each algorithm chooses the next city, and whether its route is the best one.
_METHODS: Mapping[str, tuple[str, str]] = MappingProxyType(
    {
        "GBFS": (
            "GBFS always expands the city that looks closest to the destination (smallest h) and "
            "ignores the cost so far.",
            "It doesn't guarantee the best route.",
        ),
        "A*": (
            "A* expands the city with the smallest f = g + h: the cost so far plus the estimate "
            "to the destination.",
            "Its route is always optimal, because h never overestimates.",
        ),
        "RBFS": (
            "RBFS follows the smallest f = g + h like A*, but forgets the branches it leaves and "
            "expands them again if it comes back.",
            "Its route is always optimal, because h never overestimates.",
        ),
        "BFS": (
            "BFS expands cities in the order it finds them and uses no estimate.",
            "It guarantees the fewest roads, not the shortest or fastest route.",
        ),
    }
)


# --- costs ----------------------------------------------------------------------------------------
def optimal_cost(results: Mapping[str, SearchResult]) -> float | None:
    """The optimal cost in the query's mode (A*'s), or ``None`` when there is no route."""
    best = results["A*"]
    return best.path_cost if best.found else None


def is_optimal(result: SearchResult, best: float | None) -> bool:
    """Whether the route costs the same as the best one, up to floating-point noise."""
    return best is not None and result.found and math.isclose(result.path_cost, best, rel_tol=1e-9)


def _extra(result: SearchResult, best: float) -> tuple[str, str]:
    """``("12.3 km", "18.2%")`` above the best cost; a tiny difference never reads as 0.0."""
    unit = "km" if result.mode is CostMode.DISTANCE else "min"
    diff = result.path_cost - best

    def text(value: float) -> str:
        return "<0.1" if value < 0.05 else f"{value:.1f}"

    return f"{text(diff)} {unit}", f"{text(100 * diff / best)}%"


def _vs_optimal(result: SearchResult, best: float | None) -> str:
    if result.status is Status.LIMIT:
        return "Stopped at limit"
    if best is None or not result.found:
        return "No route"
    if is_optimal(result, best):
        return OPTIMAL
    diff, percent = _extra(result, best)
    return f"+{diff} (+{percent})"


# --- table ----------------------------------------------------------------------------------------
def comparison_rows(
    results: Mapping[str, SearchResult], cities: Mapping[str, City]
) -> list[dict[str, Any]]:
    """One row per algorithm, GBFS first; missing values are ``None``."""
    best = optimal_cost(results)
    rows = []
    for name in ALGORITHM_ORDER:
        r = results[name]
        # In distance mode the minutes always assume Normal traffic (D-018).
        minutes = "Time (min)" if r.mode is CostMode.TIME else "Time (min, normal traffic)"
        rows.append(
            {
                "Algorithm": name,
                "Distance (km)": r.path_km if r.found else None,
                minutes: r.path_minutes if r.found else None,
                VS_OPTIMAL: _vs_optimal(r, best),
                "Cities expanded": r.nodes_expanded,
                "Re-expanded": r.re_expansions,
                "Max memory": r.max_memory,
                "Runtime (ms)": r.runtime_ms,
                # Last, because a long route would push the numbers out of view.
                "Route": route_text(r, cities) or None,
            }
        )
    return rows


def style_table(rows: list[dict[str, Any]]) -> Styler:
    """The rows as a table: optimal rows highlighted, numbers rounded, missing values as a dash."""
    table = pd.DataFrame(rows)
    formats: dict[Any, Any] = {
        column: "{:,.1f}" for column in table.columns if "(km)" in column or "(min" in column
    }
    formats |= {column: "{:,}" for column in ("Cities expanded", "Re-expanded", "Max memory")}
    formats["Runtime (ms)"] = "{:,.2f}"

    def highlight(row: pd.Series) -> list[str]:
        css = f"background-color: {OPTIMAL_COLOR}" if row[VS_OPTIMAL] == OPTIMAL else ""
        return [css] * len(row)

    return table.style.format(formats, na_rep=NO_VALUE).apply(highlight, axis=1)


# --- explanations ---------------------------------------------------------------------------------
def _cities(count: int) -> str:
    return f"{count:,} {'city' if count == 1 else 'cities'}"


def _versus(count: int, reference: int, noun: str) -> str:
    """``"5 fewer cities than A* (2 vs 7)"`` or ``"as many cities as A* (7)"``."""
    if count == reference:
        return f"as many cities {noun}as A* ({count:,})"
    word = "fewer" if count < reference else "more"
    gap = abs(count - reference)
    plural = "city" if gap == 1 else "cities"
    return f"{gap:,} {word} {plural} {noun}than A* ({count:,} vs {reference:,})"


def _longer(result: SearchResult, best: float) -> str:
    """``"12.3 km (18.2%) longer"`` or, in time mode, ``"4.0 min (7.5%) slower"``."""
    diff, percent = _extra(result, best)
    word = "longer" if result.mode is CostMode.DISTANCE else "slower"
    return f"{diff} ({percent}) {word}"


def _explain_no_route(results: Mapping[str, SearchResult]) -> list[str]:
    rbfs = results["RBFS"]
    if rbfs.status is Status.LIMIT:
        last = (
            f"RBFS stopped at its limit of {RBFS_MAX_EXPANSIONS:,} expansions. It forgets where it "
            "has been, so it can't prove that no route exists."
        )
    else:
        last = f"RBFS proved it too, after expanding {_cities(rbfs.nodes_expanded)}."
    reached = _cities(results["A*"].nodes_expanded)
    return [
        "No route exists with the closed roads. GBFS, A* and BFS proved it by expanding every city "
        f"they could reach ({reached}).",
        last,
    ]


def explain_all(results: Mapping[str, SearchResult]) -> list[str]:
    """What the four results show, one point per entry, built from their numbers."""
    best = optimal_cost(results)
    if best is None:
        return _explain_no_route(results)
    gbfs, astar, rbfs, bfs = (results[name] for name in ALGORITHM_ORDER)

    if is_optimal(gbfs, best):
        quality = "GBFS found an optimal route this time, although it doesn't guarantee one."
    else:
        quality = f"GBFS's route is {_longer(gbfs, best)} than A*'s optimal one."
    points = [f"{quality} It expanded {_versus(gbfs.nodes_expanded, astar.nodes_expanded, '')}."]

    if rbfs.found:
        points.append(
            f"RBFS found a route as good as A*'s. It expanded {_cities(rbfs.nodes_expanded)}, "
            f"{rbfs.re_expansions:,} of them repeats, and held "
            f"{_versus(rbfs.max_memory, astar.max_memory, 'in memory ')}."
        )
    else:
        points.append(
            f"RBFS stopped at its limit of {RBFS_MAX_EXPANSIONS:,} expansions before it found a "
            "route."
        )

    if is_optimal(bfs, best):
        points.append(
            f"BFS took the fewest roads ({bfs.path_edges}), and here that is also optimal."
        )
    else:
        points.append(
            f"BFS took the fewest roads ({bfs.path_edges}), but its route is "
            f"{_longer(bfs, best)} than the optimal one."
        )

    if gbfs.mode is CostMode.TIME:
        points.append(
            "GBFS ignores traffic: it only looks at h, so it goes through the same cities in every "
            "traffic scenario."
        )
    return points


def explain_one(result: SearchResult) -> list[str]:
    """How one algorithm searched, what it guarantees and what it did on this query."""
    method, guarantee = _METHODS[result.algorithm]
    work = f"It expanded {_cities(result.nodes_expanded)}"
    if result.re_expansions:
        work += f", {result.re_expansions:,} of them repeats,"
    work += (
        f" and held at most {_cities(result.max_memory)} in memory."
        if result.found
        else " without finding a route."
    )
    return [method, f"{work} {guarantee}", "Choose All to compare it with the other algorithms."]
