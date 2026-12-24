"""Batch experiments for the report (spec §8, ``docs/PHASE6_EXPERIMENTS.md``).

``run_experiments`` runs every algorithm on every ordered city pair in every configuration and
returns one table. The summary functions turn that table into the report's smaller ones; they only
read it, so they can run on any part of it. Column names are English; the report's Albanian labels
are added later (D-008).

``uv run python -m kosovo_route_finder.experiments`` runs all of it and writes ``results/``.
"""

import argparse
import dataclasses
import itertools
import json
import math
import os
import platform
import tempfile
import time
from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from pathlib import Path
from statistics import median
from types import MappingProxyType
from typing import Any, NamedTuple

import pandas as pd

from kosovo_route_finder.compare import is_optimal
from kosovo_route_finder.config import DISTANCE_MODE_MINUTES_SCENARIO, RESULTS_DIR
from kosovo_route_finder.display import ALGORITHM_ORDER
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork, SearchGraph, load_network, make_view
from kosovo_route_finder.heuristics import Heuristic, make_heuristic
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_on_view

Pair = tuple[str, str]

#: The four configurations, in report order. Traffic doesn't change distances, so distance has one.
CONFIGS: Mapping[str, tuple[CostMode, Scenario]] = MappingProxyType(
    {
        "distance": (CostMode.DISTANCE, DISTANCE_MODE_MINUTES_SCENARIO),
        "time_no_traffic": (CostMode.TIME, Scenario.NO_TRAFFIC),
        "time_normal": (CostMode.TIME, Scenario.NORMAL),
        "time_rush_hour": (CostMode.TIME, Scenario.RUSH_HOUR),
    }
)

#: Runs per search; the runtime is their median (D-017).
REPEATS = 5

#: Upper limits (%) of the extra-cost bands and their columns; each band includes its limit.
EXTRA_BANDS: Mapping[str, float] = MappingProxyType(
    {
        "worse_0_10": 10,
        "worse_10_25": 25,
        "worse_25_50": 50,
        "worse_50_100": 100,
        "worse_over_100": math.inf,
    }
)

#: Pairs this many roads apart or more form one group: there are only a few of them.
MAX_HOPS_GROUP = 6

#: Scenario changes compared by ``summarise_traffic``.
SCENARIO_CHANGES: tuple[tuple[str, str], ...] = (
    ("time_no_traffic", "time_normal"),
    ("time_normal", "time_rush_hour"),
    ("time_no_traffic", "time_rush_hour"),
)

#: Separates the cities (and roads) of a route in ``SearchResult.to_row``.
ROUTE_SEPARATOR = " > "

#: Where the cut-off test starts.
CUTOFF_START = "prishtine"

#: What each case shows, for the printed summary.
CASE_TITLES: Mapping[str, str] = MappingProxyType(
    {
        "gbfs_worst": "GBFS at its worst",
        "rush_hour": "Rush hour changes A*'s route",
        "rbfs_repeats": "RBFS repeats its work",
        "bfs_longer": "Fewer roads, but more km",
        "gbfs_best": "GBFS at its best",
    }
)

#: Decimals in the CSV files: hides floating-point noise, keeps runtimes to the nanosecond.
CSV_DECIMALS = 6

#: ``SearchResult.to_row`` columns that say nothing here, because the trace is off.
_TRACE_COLUMNS = ("trace_steps", "trace_truncated")


def all_pairs(network: RoadNetwork) -> list[Pair]:
    """Every ordered (start, goal) pair of different cities, sorted by id (D-016)."""
    ids = sorted(network.cities)
    return [(start, goal) for start in ids for goal in ids if start != goal]


def _timed_search(
    view: SearchGraph, algorithm: str, start: str, goal: str, h: Heuristic, repeats: int
) -> SearchResult:
    """One search run ``repeats`` times; the result carries the median runtime.

    Everything else must be the same each time, so every search is also a determinism check.
    """
    runs = [
        run_on_view(view, algorithm, start, goal, h, record_trace=False) for _ in range(repeats)
    ]
    runtime_ms = median(run.runtime_ms for run in runs)
    first, *others = (dataclasses.replace(run, runtime_ms=runtime_ms) for run in runs)
    if any(other != first for other in others):
        raise RuntimeError(f"{algorithm} gave different results for {start} -> {goal}")
    return first


def _rows(config: str, results: Mapping[str, SearchResult]) -> list[dict[str, Any]]:
    """One row per algorithm for one pair, compared with A*'s optimal cost."""
    best = results["A*"].path_cost
    rows = []
    for result in results.values():
        optimal = is_optimal(result, best)
        # Exactly 0 when optimal, so rounding noise never counts as a worse route.
        extra = 0.0 if optimal else result.path_cost - best
        row = {"config": config} | result.to_row()
        for column in _TRACE_COLUMNS:
            del row[column]
        rows.append(
            row
            | {
                "hops": results["BFS"].path_edges,
                "optimal_cost": best,
                "is_optimal": optimal,
                "extra_cost": extra,
                "extra_pct": 100 * extra / best if extra else 0.0,
            }
        )
    return rows


def run_experiments(
    network: RoadNetwork, pairs: Iterable[Pair] | None = None, *, repeats: int = REPEATS
) -> pd.DataFrame:
    """Every algorithm on every pair (default: all of them) in every configuration.

    One row per search, ordered by configuration, pair and algorithm. On top of the
    ``SearchResult`` columns:

    * ``config``: key of ``CONFIGS``
    * ``hops``: the fewest roads between the two cities (BFS's route)
    * ``optimal_cost``, ``is_optimal``, ``extra_cost``, ``extra_pct``: against A*'s route, in the
      configuration's unit (km or min)

    All searches of a configuration share one view and run right after each other, so no
    algorithm is timed on cold data more often than another (D-046).
    """
    if repeats < 1:
        raise ValueError(f"repeats must be at least 1, got {repeats}")
    pairs = all_pairs(network) if pairs is None else list(pairs)
    rows: list[dict[str, Any]] = []
    for config, (mode, scenario) in CONFIGS.items():
        view = make_view(network, mode, scenario)
        heuristics = {
            goal: make_heuristic(view.cities, goal, mode)
            for goal in dict.fromkeys(goal for _, goal in pairs)
        }
        for start, goal in pairs:
            h = heuristics[goal]
            results = {
                name: _timed_search(view, name, start, goal, h, repeats) for name in ALGORITHM_ORDER
            }
            rows += _rows(config, results)
    return pd.DataFrame(rows)


# --- summaries ------------------------------------------------------------------------------------
def _extra_bands(rows: pd.DataFrame) -> dict[str, int]:
    """How many routes are optimal and how many fall into each extra-cost band."""
    worse = rows.loc[~rows["is_optimal"], "extra_pct"]
    counts = {"optimal": int(rows["is_optimal"].sum())}
    lower = 0.0
    for band, upper in EXTRA_BANDS.items():
        counts[band] = ((worse > lower) & (worse <= upper)).sum()
        lower = upper
    return counts


def summarise(table: pd.DataFrame) -> pd.DataFrame:
    """Work, memory and route quality per configuration and algorithm.

    ``extra_pct_mean`` is over all pairs (optimal ones count as 0); ``extra_pct_mean_worse`` is
    over the non-optimal routes only, and empty when there are none.
    """
    rows = []
    for (config, algorithm), group in table.groupby(["config", "algorithm"], sort=False):
        expanded, re_expanded = group["nodes_expanded"], group["re_expansions"]
        worse = group.loc[~group["is_optimal"], "extra_pct"]
        rows.append(
            {
                "config": config,
                "algorithm": algorithm,
                "pairs": len(group),
                "expanded_mean": expanded.mean(),
                "expanded_median": expanded.median(),
                "expanded_max": expanded.max(),
                "re_expanded_mean": re_expanded.mean(),
                "re_expanded_median": re_expanded.median(),
                "memory_mean": group["max_memory"].mean(),
                "memory_max": group["max_memory"].max(),
                "non_optimal": len(worse),
                "non_optimal_pct": 100 * len(worse) / len(group),
                "extra_pct_mean": group["extra_pct"].mean(),
                "extra_pct_mean_worse": worse.mean(),
                "extra_pct_max": group["extra_pct"].max(),
            }
            | _extra_bands(group)
        )
    return pd.DataFrame(rows)


def summarise_runtime(table: pd.DataFrame) -> pd.DataFrame:
    """Mean and median runtime, and the median as a multiple of GBFS's.

    Kept apart from ``summarise``, because these numbers change with every run (D-046).
    """
    rows = []
    for config, in_config in table.groupby("config", sort=False):
        medians = in_config.groupby("algorithm", sort=False)["runtime_ms"].median()
        for algorithm, group in in_config.groupby("algorithm", sort=False):
            rows.append(
                {
                    "config": config,
                    "algorithm": algorithm,
                    "runtime_ms_mean": group["runtime_ms"].mean(),
                    "runtime_ms_median": medians[algorithm],
                    "median_vs_gbfs": medians[algorithm] / medians["GBFS"],
                }
            )
    return pd.DataFrame(rows)


def summarise_hops(table: pd.DataFrame) -> pd.DataFrame:
    """Averages by how many roads apart the cities are (``MAX_HOPS_GROUP`` or more: one group)."""
    grouped = table.assign(hops=table["hops"].clip(upper=MAX_HOPS_GROUP))
    order = {config: i for i, config in enumerate(CONFIGS)}
    rows: list[dict[str, Any]] = []
    for (config, hops, algorithm), group in grouped.groupby(
        ["config", "hops", "algorithm"], sort=False
    ):
        rows.append(
            {
                "config": config,
                "hops": f"{hops}+" if hops == MAX_HOPS_GROUP else str(hops),
                "algorithm": algorithm,
                "pairs": len(group),
                "expanded_mean": group["nodes_expanded"].mean(),
                "memory_mean": group["max_memory"].mean(),
                "extra_pct_mean": group["extra_pct"].mean(),
            }
        )
    rows.sort(key=lambda row: (order[row["config"]], row["hops"]))  # stable: keeps algorithms
    return pd.DataFrame(rows)


def summarise_traffic(table: pd.DataFrame) -> pd.DataFrame:
    """On how many pairs each algorithm goes through other cities when the traffic changes."""
    paths = table.set_index(["config", "algorithm", "start", "goal"])["path"].sort_index()
    rows = []
    for before, after in SCENARIO_CHANGES:
        for algorithm in ALGORITHM_ORDER:
            old, new = paths.loc[before, algorithm], paths.loc[after, algorithm]
            changed = int((old != new).sum())
            rows.append(
                {
                    "before": before,
                    "after": after,
                    "algorithm": algorithm,
                    "pairs": len(old),
                    "changed": changed,
                    "changed_pct": 100 * changed / len(old),
                }
            )
    return pd.DataFrame(rows)


def summarise_directions(table: pd.DataFrame) -> pd.DataFrame:
    """Whether A to B costs the same as B to A. ``pairs`` counts each two cities once.

    ``one_way_optimal`` counts the pairs where only one of the two directions is optimal.
    """
    columns = ["config", "algorithm", "start", "goal", "path_cost", "is_optimal"]
    there = table.loc[table["start"] < table["goal"], columns]
    back = table[columns].rename(columns={"start": "goal", "goal": "start"})
    both = there.merge(back, on=columns[:4], suffixes=("", "_back"), validate="one_to_one")
    rows = []
    for (config, algorithm), group in both.groupby(["config", "algorithm"], sort=False):
        costs = zip(group["path_cost"], group["path_cost_back"], strict=True)
        gaps = [0.0 if math.isclose(a, b, rel_tol=1e-9) else abs(a - b) for a, b in costs]
        rows.append(
            {
                "config": config,
                "algorithm": algorithm,
                "pairs": len(group),
                "different_cost": sum(gap > 0 for gap in gaps),
                "one_way_optimal": (group["is_optimal"] != group["is_optimal_back"]).sum(),
                "difference_max": max(gaps),
            }
        )
    return pd.DataFrame(rows)


def run_cutoff(network: RoadNetwork) -> pd.DataFrame:
    """Search for each city with a single neighbour while all its roads are closed.

    Shows who can prove that no route exists: RBFS runs into its limit instead (D-031).
    """
    neighbours: dict[str, set[str]] = {city: set() for city in network.cities}
    for pair in network.roads_by_pair:
        a, b = pair
        neighbours[a].add(b)
        neighbours[b].add(a)
    mode, scenario = CONFIGS["distance"]
    rows = []
    for city in sorted(neighbours):
        if len(neighbours[city]) != 1 or city == CUTOFF_START:
            continue
        closed = [road.id for road in network.roads_by_pair[frozenset({city, *neighbours[city]})]]
        view = make_view(network, mode, scenario, closed)
        for name in ALGORITHM_ORDER:
            result = run_on_view(view, name, CUTOFF_START, city, record_trace=False)
            rows.append(
                {
                    "city": city,
                    "closed_roads": len(closed),
                    "algorithm": name,
                    "status": result.status.value,
                    "nodes_expanded": result.nodes_expanded,
                }
            )
    return pd.DataFrame(rows)


# --- example cases --------------------------------------------------------------------------------
class Case(NamedTuple):
    """One example for the report; ``value`` is what it was picked for (see ``pick_cases``)."""

    key: str
    config: str
    start: str
    goal: str
    value: float


def _by_pair(table: pd.DataFrame) -> pd.DataFrame:
    """One row per (config, start, goal); ``wide[column, algorithm]`` is one algorithm's value."""
    wide = table.set_index(["config", "start", "goal", "algorithm"]).unstack("algorithm")
    assert isinstance(wide, pd.DataFrame)  # always: the table has several value columns
    return wide


def _pick(key: str, wide: pd.DataFrame, values: pd.Series, allowed: pd.Series) -> list[Case]:
    """The allowed pair with the largest positive value, or nothing if there is none.

    Many pairs tie, mostly with their own reverse. Ties go to the shorter route (A*'s number of
    roads), then to the first start id, goal id and configuration.
    """
    order = list(CONFIGS)
    candidates = [
        # Rounded, so floating-point noise never decides between equal pairs.
        (-round(float(value), 6), int(edges), start, goal, order.index(config))
        for (config, start, goal), value, edges, ok in zip(
            wide.index, values, wide["path_edges", "A*"], allowed, strict=True
        )
        if ok and round(float(value), 6) > 0
    ]
    if not candidates:
        return []
    value, _, start, goal, config = min(candidates)
    return [Case(key, order[config], start, goal, -value)]


def _rush_hour_savings(wide: pd.DataFrame, network: RoadNetwork) -> pd.Series:
    """Per rush-hour pair: minutes A* saves by leaving the route it takes in normal traffic.

    0 where A* keeps its route, and where GBFS changes its own.
    """
    view = make_view(network, *CONFIGS["time_rush_hour"])
    normal, rush = wide.loc["time_normal"], wide.loc["time_rush_hour"]
    costs = dict(zip(rush.index, rush["path_cost", "A*"], strict=True))
    savings: list[float] = []
    for pair, cost in costs.items():
        before, after = normal.loc[pair, "path"], rush.loc[pair, "path"]
        if before["A*"] == after["A*"] or before["GBFS"] != after["GBFS"]:
            savings.append(0.0)
            continue
        cities = before["A*"].split(ROUTE_SEPARATOR)
        stay = sum(view.cost(a, b) for a, b in itertools.pairwise(cities))
        savings.append(stay - cost)
    return pd.Series(savings, index=rush.index)


def pick_cases(table: pd.DataFrame, network: RoadNetwork) -> list[Case]:
    """The report's examples, chosen by rule so that they stay right if the data changes.

    * ``gbfs_worst``: GBFS's largest extra cost (%), by distance
    * ``rush_hour``: rush hour moves A* to other cities but not GBFS; most minutes saved
    * ``rbfs_repeats``: most RBFS re-expansions, in any configuration
    * ``bfs_longer``: BFS uses fewer roads than A*, for the most extra km. Strictly fewer: with as
      many roads, only BFS's tie-break is unlucky (D-046)
    * ``gbfs_best``: GBFS is optimal and saves the most expansions against A*, in any configuration

    A case is left out when no pair fits its rule, which can happen on a part of the pairs.
    """
    wide = _by_pair(table)
    distance = wide.loc[["distance"]]
    rush = wide.loc[["time_rush_hour"]]
    savings = _rush_hour_savings(wide, network)
    saved = wide["nodes_expanded", "A*"] - wide["nodes_expanded", "GBFS"]
    return [
        *_pick("gbfs_worst", distance, distance["extra_pct", "GBFS"], distance["found", "GBFS"]),
        *_pick("rush_hour", rush, savings, savings > 0),
        *_pick("rbfs_repeats", wide, wide["re_expansions", "RBFS"], wide["found", "RBFS"]),
        *_pick(
            "bfs_longer",
            distance,
            distance["path_km", "BFS"] - distance["path_km", "A*"],
            distance["path_edges", "BFS"] < distance["path_edges", "A*"],
        ),
        *_pick("gbfs_best", wide, saved, wide["is_optimal", "GBFS"]),
    ]


def cases_table(cases: Iterable[Case], table: pd.DataFrame, network: RoadNetwork) -> pd.DataFrame:
    """The four results of every case, and those of the search it is compared with.

    ``role`` is ``case``, ``reverse`` (``gbfs_worst`` the other way round) or ``before``
    (``rush_hour`` in normal traffic). A comparison is left out if ``table`` doesn't have it.
    """
    rows = []
    for case in cases:
        searches = [("case", case.config, case.start, case.goal)]
        if case.key == "gbfs_worst":
            searches.append(("reverse", case.config, case.goal, case.start))
        if case.key == "rush_hour":
            searches.append(("before", "time_normal", case.start, case.goal))
        for role, config, start, goal in searches:
            found = table[
                (table["config"] == config) & (table["start"] == start) & (table["goal"] == goal)
            ]
            for row in found.to_dict("records"):
                cities = [network.cities[c].name for c in row["path"].split(ROUTE_SEPARATOR)]
                rows.append(
                    {
                        "case": case.key,
                        "role": role,
                        "value": case.value,
                        "config": config,
                        "start": start,
                        "goal": goal,
                        "algorithm": row["algorithm"],
                        "route": ROUTE_SEPARATOR.join(cities),
                        "path_roads": row["path_roads"],
                        "path_edges": row["path_edges"],
                        "path_km": row["path_km"],
                        "path_minutes": row["path_minutes"],
                        "extra_pct": row["extra_pct"],
                        "nodes_expanded": row["nodes_expanded"],
                        "re_expansions": row["re_expansions"],
                        "max_memory": row["max_memory"],
                    }
                )
    return pd.DataFrame(rows)


def case_steps(case: Case, network: RoadNetwork) -> pd.DataFrame:
    """GBFS and A* step by step on one case: why they choose different cities.

    ``frontier`` lists the cities each could go to next, best first by its own rule, with their
    h. GBFS only ever sees h; its g and f are empty.
    """
    mode, scenario = CONFIGS[case.config]
    view = make_view(network, mode, scenario)
    h = make_heuristic(view.cities, case.goal, mode)
    rows = []
    for name in ("GBFS", "A*"):
        for step in run_on_view(view, name, case.start, case.goal, h).trace:
            frontier = [f"{network.cities[c].name} (h={h(c):.1f})" for c in step.frontier]
            rows.append(
                {
                    "algorithm": name,
                    "step": step.step,
                    "event": step.event.value,
                    "city": network.cities[step.current].name,
                    "g": step.g,
                    "h": step.h,
                    "f": step.f,
                    "frontier": ", ".join(frontier),
                }
            )
    return pd.DataFrame(rows)


# --- command line ---------------------------------------------------------------------------------
def compute_tables(network: RoadNetwork, repeats: int = REPEATS) -> dict[str, pd.DataFrame]:
    """Everything the experiments measure, by the name of its CSV file."""
    results = run_experiments(network, repeats=repeats)
    cases = pick_cases(results, network)
    worst = next(case for case in cases if case.key == "gbfs_worst")
    return {
        "experiments": results,
        "summary": summarise(results),
        "runtime": summarise_runtime(results),
        "hops": summarise_hops(results),
        "traffic": summarise_traffic(results),
        "directions": summarise_directions(results),
        "cutoff": run_cutoff(network),
        "cases": cases_table(cases, results, network),
        "case_steps": case_steps(worst, network),
    }


def cpu_model(cpuinfo: Path = Path("/proc/cpuinfo")) -> str:
    """The processor's name, because runtimes mean nothing without it."""
    if cpuinfo.exists():
        for line in cpuinfo.read_text(encoding="utf-8").splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()
    return platform.processor() or "unknown"


def run_info(network: RoadNetwork, searches: int, repeats: int) -> dict[str, Any]:
    """How the results were made. No user or computer name: the file is in git."""
    return {
        "date": date.today().isoformat(),
        "python": platform.python_version(),
        "system": platform.system(),
        "cpu": cpu_model(),
        "cities": len(network.cities),
        "roads": len(network.roads),
        "searches": searches,
        "repeats": repeats,
    }


def write_results(
    tables: Mapping[str, pd.DataFrame], info: Mapping[str, Any], folder: Path
) -> None:
    """The CSV files and ``run_info.json``."""
    for name, table in tables.items():
        # The byte order mark tells Excel that the file is UTF-8, so it shows ë and ç.
        table.round(CSV_DECIMALS).to_csv(
            folder / f"{name}.csv", index=False, encoding="utf-8-sig", lineterminator="\n"
        )
    text = json.dumps(info, indent=2, ensure_ascii=False)
    (folder / "run_info.json").write_text(text + "\n", encoding="utf-8")


def write_report(tables: Mapping[str, pd.DataFrame], network: RoadNetwork, folder: Path) -> None:
    """The Albanian charts, maps and Word tables."""
    # Imported here, so that --no-report works without matplotlib and python-docx.
    from kosovo_route_finder import mapdata, report_charts, report_tables

    figures = report_charts.build_charts(tables["summary"], tables["runtime"], tables["hops"])
    figures |= report_charts.build_maps(
        tables["cases"], network, mapdata.load_road_geometry(), mapdata.load_border()
    )
    for name, figure in figures.items():
        report_charts.save_png(figure, folder / f"{name}.png")
    names = ("summary", "traffic", "directions", "runtime", "cutoff", "cases", "case_steps")
    word_tables = report_tables.build_tables(**{n: tables[n] for n in names}, network=network)
    report_tables.save_docx(word_tables, folder / "tables.docx")


def summary_text(tables: Mapping[str, pd.DataFrame]) -> str:
    """The main numbers and the example cases, for the terminal."""
    both = tables["summary"].merge(tables["runtime"], on=["config", "algorithm"])
    lines = [
        f"{'':<23}{'cities expanded':>17}{'not optimal':>13}{'extra cost':>12}{'runtime':>11}",
        f"{'':<23}{'mean':>9}{'median':>8}{'% of pairs':>13}{'mean %':>12}{'median ms':>11}",
    ]
    for row in both.to_dict("records"):
        lines.append(
            f"{row['config']:<17}{row['algorithm']:<6}{row['expanded_mean']:>9.1f}"
            f"{row['expanded_median']:>8.1f}{row['non_optimal_pct']:>13.1f}"
            f"{row['extra_pct_mean']:>12.1f}{row['runtime_ms_median']:>11.3f}"
        )
    cases = tables["cases"]
    for (key, config), group in cases[cases["role"] == "case"].groupby(
        ["case", "config"], sort=False
    ):
        lines += ["", f"{CASE_TITLES[key]} ({config})"]
        lines += [
            f"  {row['algorithm']:<5}{row['path_km']:>7.1f} km{row['path_minutes']:>7.1f} min"
            f"{row['nodes_expanded']:>8,} expanded  {row['route']}"
            for row in group.to_dict("records")
        ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> None:
    """Run all experiments and write the results, then print a summary."""
    parser = argparse.ArgumentParser(
        prog="python -m kosovo_route_finder.experiments",
        description="Compare the algorithms on every pair of cities and write the results.",
    )
    parser.add_argument(
        "--repeats", type=int, default=REPEATS, help="runs per search (default: %(default)s)"
    )
    parser.add_argument(
        "--out", type=Path, default=RESULTS_DIR, help="output folder (default: %(default)s)"
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="only the CSV files; an existing report folder is left as it is",
    )
    args = parser.parse_args(argv)
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    started = time.perf_counter()
    print("Running every algorithm on every pair of cities ...", flush=True)
    network = load_network()
    tables = compute_tables(network, args.repeats)
    info = run_info(network, len(tables["experiments"]), args.repeats)
    # Everything is written next to the old results first, so an error can't leave a mix of both.
    with tempfile.TemporaryDirectory(dir=out, prefix=".new-") as name:
        new = Path(name)
        write_results(tables, info, new)
        if not args.no_report:
            print("Drawing the charts, maps and tables ...", flush=True)
            (new / "report").mkdir()
            write_report(tables, network, new / "report")
            (out / "report").mkdir(exist_ok=True)
        files = sorted(path for path in new.rglob("*") if path.is_file())
        for path in files:
            os.replace(path, out / path.relative_to(new))

    print(f"\n{summary_text(tables)}\n")
    seconds = time.perf_counter() - started
    print(f"{info['searches']:,} searches, {len(files)} files in {out} ({seconds:.0f} s)")


if __name__ == "__main__":
    main()
