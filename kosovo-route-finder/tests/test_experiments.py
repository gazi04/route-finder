"""The experiments: runner, summaries and example cases (PHASE6_EXPERIMENTS.md)."""

import dataclasses
import io
import itertools
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from kosovo_route_finder import experiments
from kosovo_route_finder.config import RBFS_MAX_EXPANSIONS
from kosovo_route_finder.display import ALGORITHM_ORDER
from kosovo_route_finder.experiments import (
    CONFIGS,
    EXTRA_BANDS,
    Case,
    Pair,
    all_pairs,
    case_steps,
    cases_table,
    cpu_model,
    main,
    pick_cases,
    run_cutoff,
    run_experiments,
    summarise,
    summarise_directions,
    summarise_hops,
    summarise_runtime,
    summarise_traffic,
)
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_on_view, run_search
from reference import ALL_CONFIGS

#: A pair where GBFS is far from optimal, its reverse, neighbours, and a long route.
PAIRS: list[Pair] = [
    ("prishtine", "kline"),
    ("kline", "prishtine"),
    ("prizren", "dragash"),
    ("vushtrri", "dragash"),
]


@pytest.fixture(scope="module")
def table(network: RoadNetwork) -> pd.DataFrame:
    return run_experiments(network, PAIRS, repeats=2)


def _records(table: pd.DataFrame) -> list[dict[str, Any]]:
    return [{str(k): v for k, v in row.items()} for row in table.to_dict("records")]


def test_configs_are_the_four_tested_ones() -> None:
    assert list(CONFIGS.values()) == ALL_CONFIGS


def test_all_pairs(network: RoadNetwork, ordered_pairs: list[Pair]) -> None:
    assert all_pairs(network) == ordered_pairs


def test_one_row_per_search_in_report_order(table: pd.DataFrame) -> None:
    keys = [(r["config"], r["start"], r["goal"], r["algorithm"]) for r in _records(table)]
    assert keys == [(c, s, g, a) for c in CONFIGS for s, g in PAIRS for a in ALGORITHM_ORDER]
    assert not {"trace_steps", "trace_truncated"} & set(table.columns)
    assert not table.isna().to_numpy().any()


def test_rows_equal_single_searches(network: RoadNetwork, table: pd.DataFrame) -> None:
    for row in _records(table):
        expected = run_search(
            network, row["algorithm"], row["start"], row["goal"], *CONFIGS[row["config"]]
        ).to_row()
        for column in ("runtime_ms", "trace_steps", "trace_truncated"):
            del expected[column]
        assert {column: row[column] for column in expected} == expected
        assert row["runtime_ms"] > 0


def test_comparison_columns(table: pd.DataFrame) -> None:
    rows = {(r["config"], r["start"], r["goal"], r["algorithm"]): r for r in _records(table)}
    for (config, start, goal, algorithm), row in rows.items():
        best = rows[config, start, goal, "A*"]["path_cost"]
        assert row["optimal_cost"] == best
        assert row["hops"] == rows[config, start, goal, "BFS"]["path_edges"]
        assert row["is_optimal"] == (row["extra_cost"] == 0) == (row["extra_pct"] == 0)
        assert row["path_cost"] == pytest.approx(best + row["extra_cost"])
        assert row["path_cost"] == pytest.approx(best * (1 + row["extra_pct"] / 100))
        assert row["extra_cost"] >= 0
        if algorithm in ("A*", "RBFS"):
            assert row["is_optimal"]
    worst = rows["distance", "prishtine", "kline", "GBFS"]
    assert not worst["is_optimal"]
    assert worst["extra_pct"] > 0


def test_runtime_is_the_median(network: RoadNetwork, monkeypatch: pytest.MonkeyPatch) -> None:
    """One slow run (100 ms) out of three must not show."""
    runtimes = itertools.cycle([100.0, 1.0, 2.0])

    def fake(*args: Any, **kwargs: Any) -> SearchResult:
        return dataclasses.replace(run_on_view(*args, **kwargs), runtime_ms=next(runtimes))

    monkeypatch.setattr(experiments, "run_on_view", fake)
    table = run_experiments(network, PAIRS[:1], repeats=3)
    assert set(table["runtime_ms"]) == {2.0}


def test_different_repeats_raise(network: RoadNetwork, monkeypatch: pytest.MonkeyPatch) -> None:
    counts = itertools.count(1)

    def fake(*args: Any, **kwargs: Any) -> SearchResult:
        return dataclasses.replace(run_on_view(*args, **kwargs), nodes_expanded=next(counts))

    monkeypatch.setattr(experiments, "run_on_view", fake)
    with pytest.raises(RuntimeError, match="GBFS gave different results for prishtine -> kline"):
        run_experiments(network, PAIRS[:1], repeats=2)


def test_repeats_must_be_positive(network: RoadNetwork) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        run_experiments(network, PAIRS[:1], repeats=0)


# --- summaries: small tables with answers worked out by hand --------------------------------------
def _row(config: str, algorithm: str, pair: str, **values: Any) -> dict[str, Any]:
    """One search between two one-letter cities, ``"ab"``; optimal unless ``extra_pct`` is given."""
    extra = values.get("extra_pct", 0.0)
    return {
        "config": config,
        "algorithm": algorithm,
        "start": pair[0],
        "goal": pair[1],
        "path": " > ".join(pair),
        "path_cost": 10.0,
        "nodes_expanded": 1,
        "re_expansions": 0,
        "max_memory": 1,
        "runtime_ms": 1.0,
        "hops": 1,
        "is_optimal": extra == 0,
        "extra_pct": extra,
    } | values


def test_summarise() -> None:
    gbfs = [0, 0, 0.1, 10, 10.1, 25, 50, 100, 100.1, 200]
    table = pd.DataFrame(
        [
            _row("distance", "GBFS", f"a{i}", extra_pct=float(extra), nodes_expanded=i)
            for i, extra in enumerate(gbfs)
        ]
        + [
            _row("distance", "RBFS", "ab", nodes_expanded=3, re_expansions=0, max_memory=4),
            _row("distance", "RBFS", "ac", nodes_expanded=5, re_expansions=1, max_memory=6),
            _row("distance", "RBFS", "ad", nodes_expanded=100, re_expansions=80, max_memory=11),
        ]
    )
    first, second = _records(summarise(table))
    assert (first["config"], first["algorithm"], first["pairs"]) == ("distance", "GBFS", 10)
    assert (first["non_optimal"], first["non_optimal_pct"]) == (8, 80)
    assert first["extra_pct_mean"] == pytest.approx(49.53)
    assert first["extra_pct_mean_worse"] == pytest.approx(495.3 / 8)
    assert first["extra_pct_max"] == 200
    assert [first[band] for band in ("optimal", *EXTRA_BANDS)] == [2, 2, 2, 1, 1, 2]

    assert (second["expanded_mean"], second["expanded_median"]) == (36, 5)
    assert second["expanded_max"] == 100
    assert (second["re_expanded_mean"], second["re_expanded_median"]) == (27, 1)
    assert (second["memory_mean"], second["memory_max"]) == (7, 11)
    assert (second["non_optimal"], second["extra_pct_mean"], second["extra_pct_max"]) == (0, 0, 0)
    assert pd.isna(second["extra_pct_mean_worse"]), "no non-optimal route, so no average"


def test_summarise_runtime() -> None:
    times = {"GBFS": [1.0, 2.0, 6.0], "RBFS": [2.0, 10.0, 90.0]}
    table = pd.DataFrame(
        [
            _row("distance", name, f"a{i}", runtime_ms=ms)
            for name, values in times.items()
            for i, ms in enumerate(values)
        ]
    )
    gbfs, rbfs = _records(summarise_runtime(table))
    assert (gbfs["runtime_ms_mean"], gbfs["runtime_ms_median"], gbfs["median_vs_gbfs"]) == (3, 2, 1)
    assert (rbfs["runtime_ms_mean"], rbfs["runtime_ms_median"], rbfs["median_vs_gbfs"]) == (
        34,
        10,
        5,
    )


def test_summarise_hops() -> None:
    """Groups come out in order, and 6 roads or more are one group."""
    table = pd.DataFrame(
        [
            _row("time_normal", "GBFS", "ab", hops=2),
            _row("distance", "GBFS", "ac", hops=7, nodes_expanded=4, max_memory=8),
            _row("distance", "A*", "ac", hops=7, nodes_expanded=9),
            _row("distance", "GBFS", "ab", hops=1),
            _row("distance", "GBFS", "ad", hops=6, nodes_expanded=2, max_memory=4, extra_pct=5.0),
        ]
    )
    rows = _records(summarise_hops(table))
    assert [(r["config"], r["hops"], r["algorithm"], r["pairs"]) for r in rows] == [
        ("distance", "1", "GBFS", 1),
        ("distance", "6+", "GBFS", 2),
        ("distance", "6+", "A*", 1),
        ("time_normal", "2", "GBFS", 1),
    ]
    far = rows[1]
    assert (far["expanded_mean"], far["memory_mean"], far["extra_pct_mean"]) == (3, 6, 2.5)


def test_summarise_traffic() -> None:
    """Only A* moves to other cities, on one of two pairs, and only in rush hour."""
    table = pd.DataFrame(
        [
            _row(config, name, pair)
            for config in CONFIGS
            for name in ALGORITHM_ORDER
            for pair in ("ab", "ac")
        ]
    )
    rush = (table["config"] == "time_rush_hour") & (table["algorithm"] == "A*")
    table.loc[rush & (table["goal"] == "c"), "path"] = "a > b > c"
    rows = _records(summarise_traffic(table.sample(frac=1, random_state=1)))
    assert len(rows) == 12
    changed = {(r["before"], r["after"], r["algorithm"]): r["changed"] for r in rows}
    assert {key: n for key, n in changed.items() if n} == {
        ("time_normal", "time_rush_hour", "A*"): 1,
        ("time_no_traffic", "time_rush_hour", "A*"): 1,
    }
    assert {r["changed_pct"] for r in rows} == {0, 50}


def test_summarise_directions() -> None:
    table = pd.DataFrame(
        [
            _row("distance", "GBFS", "ab", path_cost=10.0),
            _row("distance", "GBFS", "ba", path_cost=10.0 + 1e-12),  # rounding, not a difference
            _row("distance", "GBFS", "ac", path_cost=30.0, extra_pct=50.0),
            _row("distance", "GBFS", "ca", path_cost=20.0),
            _row("distance", "GBFS", "bc", path_cost=30.0, extra_pct=200.0),
            _row("distance", "GBFS", "cb", path_cost=25.0, extra_pct=150.0),
        ]
    )
    [row] = _records(summarise_directions(table))
    assert (row["pairs"], row["different_cost"], row["one_way_optimal"]) == (3, 2, 1)
    assert row["difference_max"] == 10


def test_run_cutoff(network: RoadNetwork) -> None:
    rows = _records(run_cutoff(network))
    cities = list(dict.fromkeys(r["city"] for r in rows))
    assert cities == ["dragash", "han_i_elezit", "leposaviq", "zubin_potok"]
    assert len(rows) == len(cities) * len(ALGORITHM_ORDER)
    for row in rows:
        if row["algorithm"] == "RBFS":
            assert (row["status"], row["nodes_expanded"]) == ("limit", RBFS_MAX_EXPANSIONS)
        else:  # every other city was reached and expanded
            assert (row["status"], row["nodes_expanded"]) == ("no_path", len(network.cities) - 1)
    assert {r["closed_roads"] for r in rows if r["city"] == "dragash"} == {2}


# --- example cases --------------------------------------------------------------------------------
def _set(table: pd.DataFrame, config: str, pair: Pair, algorithm: str, **values: Any) -> None:
    """Overwrite some values of one search."""
    row = (
        (table["config"] == config)
        & (table["start"] == pair[0])
        & (table["goal"] == pair[1])
        & (table["algorithm"] == algorithm)
    )
    assert row.sum() == 1
    for column, value in values.items():
        table.loc[row, column] = value


@pytest.fixture
def plain(network: RoadNetwork) -> pd.DataFrame:
    """Real rows of three pairs with nothing special about them: no rule picks any."""
    table = run_experiments(
        network, [("prizren", "dragash"), ("dragash", "prizren"), ("peje", "istog")], repeats=1
    )
    same = {"nodes_expanded": 5, "re_expansions": 0, "path_edges": 2, "path_km": 10.0}
    table = table.assign(**same, path="peje > istog", extra_pct=0.0, is_optimal=True)
    assert pick_cases(table, network) == []
    return table


def test_case_gbfs_worst(network: RoadNetwork, plain: pd.DataFrame) -> None:
    """Only distance counts, and the largest value wins."""
    _set(plain, "distance", ("prizren", "dragash"), "GBFS", extra_pct=20.0)
    _set(plain, "distance", ("peje", "istog"), "GBFS", extra_pct=30.0)
    _set(plain, "time_normal", ("dragash", "prizren"), "GBFS", extra_pct=90.0)
    _set(plain, "distance", ("dragash", "prizren"), "BFS", extra_pct=99.0)
    assert pick_cases(plain, network) == [Case("gbfs_worst", "distance", "peje", "istog", 30)]


def test_case_ties(network: RoadNetwork, plain: pd.DataFrame) -> None:
    """Equal up to rounding: fewer roads first, then the ids."""
    for pair, noise in ((("prizren", "dragash"), 1e-9), (("dragash", "prizren"), 0.0)):
        _set(plain, "distance", pair, "GBFS", extra_pct=20.0 + noise)
    assert pick_cases(plain, network)[0][2:] == ("dragash", "prizren", 20)
    _set(plain, "distance", ("prizren", "dragash"), "A*", path_edges=1)
    assert pick_cases(plain, network)[0][2:] == ("prizren", "dragash", 20)


def test_case_rush_hour(network: RoadNetwork, plain: pd.DataFrame) -> None:
    """The value is the rush-hour cost of A*'s normal route minus that of its new one."""
    pair = ("peje", "istog")
    stay = run_search(network, "A*", *pair, *CONFIGS["time_rush_hour"])
    assert stay.path == pair
    detour = "peje > kline > istog"
    _set(plain, "time_rush_hour", pair, "A*", path=detour, path_cost=stay.path_cost - 3)
    assert pick_cases(plain, network) == [Case("rush_hour", "time_rush_hour", *pair, 3)]
    _set(plain, "time_rush_hour", pair, "GBFS", path=detour)
    assert pick_cases(plain, network) == [], "GBFS must keep its route"


def test_case_rbfs_repeats(network: RoadNetwork, plain: pd.DataFrame) -> None:
    _set(plain, "distance", ("prizren", "dragash"), "RBFS", re_expansions=7)
    _set(plain, "time_no_traffic", ("peje", "istog"), "RBFS", re_expansions=9)
    _set(plain, "time_normal", ("peje", "istog"), "RBFS", re_expansions=9)
    assert pick_cases(plain, network) == [
        Case("rbfs_repeats", "time_no_traffic", "peje", "istog", 9)
    ]


def test_case_bfs_longer(network: RoadNetwork, plain: pd.DataFrame) -> None:
    """A longer BFS route with as many roads as A*'s doesn't count."""
    _set(plain, "distance", ("prizren", "dragash"), "BFS", path_km=99.0)
    _set(plain, "distance", ("peje", "istog"), "BFS", path_km=14.0, path_edges=1)
    assert pick_cases(plain, network) == [Case("bfs_longer", "distance", "peje", "istog", 4)]


def test_case_gbfs_best(network: RoadNetwork, plain: pd.DataFrame) -> None:
    """GBFS must be optimal, however few cities it expands."""
    _set(plain, "time_normal", ("peje", "istog"), "GBFS", nodes_expanded=1, is_optimal=False)
    _set(plain, "time_rush_hour", ("prizren", "dragash"), "GBFS", nodes_expanded=2)
    assert pick_cases(plain, network) == [
        Case("gbfs_best", "time_rush_hour", "prizren", "dragash", 3)
    ]


def test_cases_table(network: RoadNetwork, table: pd.DataFrame) -> None:
    cases = [
        Case("gbfs_worst", "distance", "prishtine", "kline", 1),
        Case("rush_hour", "time_rush_hour", "kline", "prishtine", 2),
        Case("gbfs_worst", "distance", "vushtrri", "dragash", 3),  # its reverse isn't in the table
    ]
    rows = _records(cases_table(cases, table, network))
    assert [(r["role"], r["config"], r["start"], r["value"]) for r in rows[::4]] == [
        ("case", "distance", "prishtine", 1),
        ("reverse", "distance", "kline", 1),
        ("case", "time_rush_hour", "kline", 2),
        ("before", "time_normal", "kline", 2),
        ("case", "distance", "vushtrri", 3),
    ]
    assert [r["algorithm"] for r in rows[:4]] == list(ALGORITHM_ORDER)
    for row in rows:
        r = run_search(
            network, row["algorithm"], row["start"], row["goal"], *CONFIGS[row["config"]]
        )
        assert row["route"] == " > ".join(network.cities[c].name for c in r.path)
        assert (row["path_km"], row["nodes_expanded"]) == (r.path_km, r.nodes_expanded)


def test_case_steps_show_why_gbfs_goes_wrong(network: RoadNetwork) -> None:
    """GBFS leaves Prishtinë for the city with the smallest h, A* for the smallest g + h."""
    rows = _records(case_steps(Case("gbfs_worst", "distance", "prishtine", "kline", 119), network))
    by_name = {name: [r for r in rows if r["algorithm"] == name] for name in ("GBFS", "A*")}
    for name, steps in by_name.items():
        r = run_search(network, name, "prishtine", "kline", *CONFIGS["distance"])
        assert [s["step"] for s in steps] == list(range(1, len(r.trace) + 1))
        assert [s["city"] for s in steps] == [network.cities[t.current].name for t in r.trace]
        assert steps[-1]["event"] == "goal"
        for step, after in itertools.pairwise(steps):
            assert step["frontier"].startswith(f"{after['city']} (h={after['h']:.1f})")
    gbfs, astar = by_name["GBFS"], by_name["A*"]
    assert gbfs[1]["h"] < astar[1]["h"], "GBFS's first choice looks closer"
    assert all(pd.isna(s["g"]) and pd.isna(s["f"]) for s in gbfs)
    assert all(s["f"] == pytest.approx(s["g"] + s["h"]) for s in astar)


# --- command line ---------------------------------------------------------------------------------
CSV_FILES = {
    f"{name}.csv"
    for name in (
        "experiments",
        "summary",
        "runtime",
        "hops",
        "traffic",
        "directions",
        "cutoff",
        "cases",
        "case_steps",
    )
}
#: These pairs fit all five case rules, and one is there in both directions.
CLI_PAIRS = [
    ("prishtine", "kline"),
    ("kline", "prishtine"),
    ("kline", "prizren"),
    ("mitrovice", "shtime"),
]


@pytest.fixture
def few_pairs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(experiments, "all_pairs", lambda _: CLI_PAIRS)


def _files(folder: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


@pytest.mark.usefixtures("few_pairs")
def test_main_writes_everything(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """All files, in a folder made on the way; a second run changes only the runtimes."""
    out = tmp_path / "new" / "results"
    main(["--repeats", "1", "--out", str(out)])
    first = _files(out)
    charts = {
        "expansions",
        "runtime",
        "non_optimal",
        "extra_cost",
        "memory_by_hops",
        "expansions_by_hops",
    }
    maps = {f"map_{key}" for key in experiments.CASE_TITLES}
    report = {f"report/{name}.png" for name in charts | maps} | {"report/tables.docx"}
    assert set(first) == CSV_FILES | {"run_info.json"} | report
    assert [path.name for path in out.iterdir() if path.name.startswith(".")] == []

    printed = capsys.readouterr().out
    for title in experiments.CASE_TITLES.values():
        assert title in printed
    assert "Prishtinë > Suharekë > Malishevë > Drenas > Klinë" in printed
    assert "64 searches, 22 files" in printed

    main(["--repeats", "1", "--out", str(out)])
    second = _files(out)
    changed = {name for name in first if first[name] != second[name]}
    with_runtime = {"experiments.csv", "runtime.csv", "report/runtime.png", "report/tables.docx"}
    assert changed <= with_runtime | {"run_info.json"}  # run_info: only if the date changed
    old, new = (
        pd.read_csv(io.BytesIO(files["experiments.csv"])).drop(columns="runtime_ms")
        for files in (first, second)
    )
    pd.testing.assert_frame_equal(old, new)


@pytest.mark.usefixtures("few_pairs")
def test_no_report_needs_no_report_packages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("matplotlib", "docx"):
        monkeypatch.setitem(sys.modules, name, None)  # importing it now fails
    for name in ("report_charts", "report_tables"):
        monkeypatch.delitem(sys.modules, f"kosovo_route_finder.{name}", raising=False)
    main(["--repeats", "1", "--no-report", "--out", str(tmp_path)])
    assert set(_files(tmp_path)) == CSV_FILES | {"run_info.json"}


@pytest.mark.usefixtures("few_pairs")
def test_error_keeps_the_old_results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "summary.csv").write_text("old", encoding="utf-8")

    def fail(*_: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(experiments, "write_report", fail)
    with pytest.raises(OSError, match="disk full"):
        main(["--repeats", "1", "--out", str(tmp_path)])
    assert _files(tmp_path) == {"summary.csv": b"old"}


def test_bad_repeats(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["--repeats", "0", "--out", str(tmp_path / "x")])
    assert "--repeats must be at least 1" in capsys.readouterr().err
    assert not (tmp_path / "x").exists()


@pytest.mark.usefixtures("few_pairs")
def test_csv_and_run_info(tmp_path: Path, network: RoadNetwork) -> None:
    main(["--repeats", "2", "--no-report", "--out", str(tmp_path)])
    text = (tmp_path / "cases.csv").read_bytes()
    assert text.startswith(b"\xef\xbb\xbf"), "Excel needs the byte order mark"
    assert "Prishtinë" in text.decode("utf-8-sig")
    summary = pd.read_csv(tmp_path / "summary.csv")
    expected = summarise(run_experiments(network, CLI_PAIRS, repeats=1))
    pd.testing.assert_frame_equal(summary, expected, check_dtype=False, atol=1e-6)

    info = json.loads((tmp_path / "run_info.json").read_text(encoding="utf-8"))
    assert set(info) == {
        "date",
        "python",
        "system",
        "cpu",
        "cities",
        "roads",
        "searches",
        "repeats",
    }
    assert (info["cities"], info["searches"], info["repeats"]) == (30, 64, 2)


def test_cpu_model(tmp_path: Path) -> None:
    cpuinfo = tmp_path / "cpuinfo"
    cpuinfo.write_text("processor\t: 0\nmodel name\t: Some CPU @ 1 GHz\n", encoding="utf-8")
    assert cpu_model(cpuinfo) == "Some CPU @ 1 GHz"
    cpuinfo.write_text("processor\t: 0\n", encoding="utf-8")
    assert cpu_model(cpuinfo)
    assert cpu_model(tmp_path / "missing")
