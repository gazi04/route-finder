"""The report's charts: what is drawn equals the tables, in the right colours and in Albanian."""

import itertools
from itertools import pairwise
from pathlib import Path
from typing import Any

import matplotlib as mpl
import numpy as np
import pandas as pd
import pytest
from matplotlib.axes import Axes
from matplotlib.colors import to_hex, to_rgb
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.text import Annotation, Text

from kosovo_route_finder.config import ALGORITHM_COLORS
from kosovo_route_finder.display import ALGORITHM_ORDER
from kosovo_route_finder.experiments import (
    CONFIGS,
    cases_table,
    pick_cases,
    run_experiments,
    summarise,
    summarise_hops,
    summarise_runtime,
)
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.mapdata import Shape, load_border, load_road_geometry, road_shape
from kosovo_route_finder.report_charts import (
    BAND_COLORS,
    CASE_ROUTES,
    MARKS,
    MIN_LABEL_GAP,
    WIDTH,
    build_charts,
    build_maps,
    save_png,
)
from kosovo_route_finder.report_labels import CASE_LABELS, COLUMN_LABELS, CONFIG_LABELS, number

NAMES = [
    "non_optimal",
    "extra_cost",
    "expansions",
    "expansions_by_hops",
    "memory_by_hops",
    "runtime",
]


@pytest.fixture(scope="module")
def tables(network: RoadNetwork) -> dict[str, pd.DataFrame]:
    """The summaries of the routes from two cities to all others: every distance occurs."""
    pairs = [(s, g) for s in ("prishtine", "kamenice") for g in sorted(network.cities) if s != g]
    results = run_experiments(network, pairs, repeats=1)
    return {
        "summary": summarise(results),
        "runtime": summarise_runtime(results),
        "hops": summarise_hops(results),
    }


@pytest.fixture(scope="module")
def charts(tables: dict[str, pd.DataFrame]) -> dict[str, Figure]:
    return build_charts(**tables)


def _column(table: pd.DataFrame, column: str, **where: str) -> list[float]:
    for key, value in where.items():
        table = table[table[key] == value]
    return [float(v) for v in table[column]]


def _xy(line: Line2D) -> tuple[list[Any], list[float]]:
    x, y = line.get_data()
    return list(np.asarray(x)), list(np.asarray(y))


def _grey(color: str) -> float:
    """Brightness in a grey print, 0 to 255."""
    red, green, blue = to_rgb(color)
    return 255 * (0.299 * red + 0.587 * green + 0.114 * blue)


def _texts(fig: Figure) -> set[str]:
    return {t.get_text() for t in fig.findobj(Text)}


def test_all_charts_at_page_width(charts: dict[str, Figure]) -> None:
    assert list(charts) == NAMES
    assert {fig.get_figwidth() for fig in charts.values()} == {WIDTH}


def test_marks_tell_algorithms_apart_without_colour() -> None:
    assert list(MARKS) == list(ALGORITHM_ORDER)
    for kind in zip(*MARKS.values(), strict=True):
        assert len(set(kind)) == len(MARKS)


def test_bands_get_darker_and_stay_apart_in_grey() -> None:
    greys = [_grey(color) for color in BAND_COLORS.values()]
    assert all(a - b > 25 for a, b in pairwise(greys)), greys


@pytest.mark.parametrize(
    ("chart", "table", "median", "mean", "decimals"),
    [
        ("expansions", "summary", "expanded_median", "expanded_mean", 1),
        ("runtime", "runtime", "runtime_ms_median", "runtime_ms_mean", 3),
    ],
)
def test_spread_charts(
    charts: dict[str, Figure],
    tables: dict[str, pd.DataFrame],
    chart: str,
    table: str,
    median: str,
    mean: str,
    decimals: int,
) -> None:
    axes = charts[chart].axes
    assert [ax.get_title(loc="left") for ax in axes] == list(CONFIG_LABELS.values())
    for ax, config in zip(axes, CONFIGS, strict=True):
        assert ax.get_xscale() == "log"
        labels = {t.get_text() for t in ax.texts}
        lines = ax.get_lines()
        for i, name in enumerate(ALGORITHM_ORDER):
            [low] = _column(tables[table], median, config=config, algorithm=name)
            [high] = _column(tables[table], mean, config=config, algorithm=name)
            join, filled, hollow = lines[3 * i : 3 * i + 3]
            assert _xy(join)[0] == [low, high]
            assert (_xy(filled)[0], _xy(hollow)[0]) == ([low], [high])
            assert filled.get_color() == ALGORITHM_COLORS[name]
            assert filled.get_marker() == MARKS[name].marker
            assert hollow.get_markerfacecolor() == "white"
            assert {number(low, decimals), number(high, decimals)} <= labels
            left, right = ax.get_xlim()
            assert left < min(low, high) <= max(low, high) < right, "inside the axis"


def test_non_optimal_chart(charts: dict[str, Figure], tables: dict[str, pd.DataFrame]) -> None:
    [ax] = charts["non_optimal"].axes
    assert ax.get_ylim()[0] == 0
    labels = ax.get_xticklabels()
    assert [t.get_text().replace("\n", " ") for t in labels] == list(CONFIG_LABELS.values())
    charts["non_optimal"].draw_without_rendering()
    boxes = [t.get_window_extent() for t in labels]
    assert all(a.x1 < b.x0 for a, b in itertools.pairwise(boxes)), "labels run into each other"
    for name, bars in zip(("GBFS", "BFS"), ax.containers, strict=True):
        shares = _column(tables["summary"], "non_optimal_pct", algorithm=name)
        assert [bar.get_height() for bar in bars] == shares
        assert {to_hex(bar.get_facecolor()) for bar in bars} == {ALGORITHM_COLORS[name]}
        assert {number(share, 1) for share in shares} <= _texts(charts["non_optimal"])


def test_extra_cost_chart(charts: dict[str, Figure], tables: dict[str, pd.DataFrame]) -> None:
    """The bands of each configuration fill the bar from 0 to 100% without gaps."""
    [ax] = charts["extra_cost"].axes
    gbfs = tables["summary"][tables["summary"]["algorithm"] == "GBFS"]
    ends = [0.0] * len(CONFIGS)
    for (band, color), bars in zip(BAND_COLORS.items(), ax.containers, strict=True):
        for i, bar in enumerate(bars):
            assert bar.get_x() == pytest.approx(ends[i])
            assert bar.get_width() == pytest.approx(
                100 * gbfs[band].iloc[i] / gbfs["pairs"].iloc[i]
            )
            assert to_hex(bar.get_facecolor()) == color
            ends[i] += bar.get_width()
    assert ends == pytest.approx([100] * len(CONFIGS))
    assert {COLUMN_LABELS[band] for band in BAND_COLORS} <= _texts(charts["extra_cost"])


@pytest.mark.parametrize(
    ("chart", "column", "scale"),
    [("memory_by_hops", "memory_mean", "linear"), ("expansions_by_hops", "expanded_mean", "log")],
)
def test_hops_charts(
    charts: dict[str, Figure],
    tables: dict[str, pd.DataFrame],
    chart: str,
    column: str,
    scale: str,
) -> None:
    fig = charts[chart]
    [ax] = fig.axes
    assert ax.get_yscale() == scale
    assert ax.get_xlabel() == COLUMN_LABELS["hops"]
    for name, line in zip(ALGORITHM_ORDER, ax.get_lines(), strict=True):
        where = {"config": "time_rush_hour", "algorithm": name}
        values = _column(tables["hops"], column, **where)
        assert _xy(line)[1] == values
        assert _xy(line)[0] == ["1", "2", "3", "4", "5", "6+"]
        assert (line.get_color(), line.get_label()) == (ALGORITHM_COLORS[name], name)
        assert number(values[-1], 1) in {t.get_text() for t in ax.texts}
    heights = sorted(
        ax.transData.transform((0, t.xy[1]))[1] * 72 / fig.dpi + t.xyann[1]
        for t in ax.texts
        if isinstance(t, Annotation)
    )
    assert all(b - a > MIN_LABEL_GAP - 1.5 for a, b in pairwise(heights)), "labels overlap"


def test_png_files_are_valid_and_reproducible(
    charts: dict[str, Figure], tables: dict[str, pd.DataFrame], tmp_path: Path
) -> None:
    before = dict(mpl.rcParams)
    save_png(charts["extra_cost"], tmp_path / "a.png")
    save_png(build_charts(**tables)["extra_cost"], tmp_path / "b.png")
    data = (tmp_path / "a.png").read_bytes()
    assert data.startswith(b"\x89PNG")
    assert data == (tmp_path / "b.png").read_bytes()
    assert dict(mpl.rcParams) == before, "matplotlib's own settings are untouched"


# --- route maps -----------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def cases(network: RoadNetwork) -> pd.DataFrame:
    """The five cases among a few pairs; together these pairs fit every rule."""
    pairs = [("prishtine", "kline"), ("kline", "prizren"), ("mitrovice", "shtime")]
    results = run_experiments(network, pairs, repeats=1)
    return cases_table(pick_cases(results, network), results, network)


@pytest.fixture(scope="module")
def maps(cases: pd.DataFrame, network: RoadNetwork) -> dict[str, Figure]:
    return build_maps(cases, network, load_road_geometry(), load_border())


def _panels(key: str) -> list[str]:
    return ["before", "case"] if key == "rush_hour" else ["case"]


def _route_lines(ax: Axes, algorithm: str, width: float) -> list[Shape]:
    lines = [
        line
        for line in ax.get_lines()
        if (line.get_color(), line.get_linewidth()) == (ALGORITHM_COLORS[algorithm], width)
    ]
    return [tuple(zip(*_xy(line), strict=True)) for line in lines]


def test_one_map_per_case(maps: dict[str, Figure]) -> None:
    assert list(CASE_ROUTES) == list(CASE_LABELS)
    assert list(maps) == [f"map_{key}" for key in CASE_LABELS]
    assert {fig.get_figwidth() for fig in maps.values()} == {WIDTH}


@pytest.mark.parametrize("key", CASE_LABELS)
def test_map_draws_both_routes(
    maps: dict[str, Figure], cases: pd.DataFrame, network: RoadNetwork, key: str
) -> None:
    """Exactly the roads of each result, its numbers in the legend and its cities by name."""
    geometry = load_road_geometry()
    axes = maps[f"map_{key}"].axes
    assert len(axes) == len(_panels(key))
    for ax, role in zip(axes, _panels(key), strict=True):
        rows = cases[(cases["case"] == key) & (cases["role"] == role)]
        results = {row["algorithm"]: row for row in rows.to_dict("records")}
        config = results["A*"]["config"]
        assert ax.get_title(loc="left") == CONFIG_LABELS[config]
        legend = ax.get_legend()
        assert legend is not None
        entries = [t.get_text() for t in legend.get_texts()]
        assert entries[2:] == [COLUMN_LABELS["start"], COLUMN_LABELS["goal"]]
        named: set[str] = set()
        for name, width, entry in zip(CASE_ROUTES[key], (5.0, 1.8), entries, strict=False):
            row = results[name]
            roads = [network.roads[r] for r in row["path_roads"].split(" > ")]
            shapes = [road_shape(road, geometry, network.cities) for road in roads]
            assert _route_lines(ax, name, width) == shapes
            column, unit = ("path_km", "km") if config == "distance" else ("path_minutes", "min")
            assert entry.startswith(f"{name}: {number(row[column], 1)} {unit}, ")
            assert f" {number(row['nodes_expanded'])} " in entry
            named |= set(row["route"].split(" > "))
        assert {t.get_text() for t in ax.texts} == named
        assert len(ax.texts) == len(named), "each name once"


def test_map_names_are_readable(maps: dict[str, Figure]) -> None:
    """No name runs into another or out of its map."""
    for key, fig in maps.items():
        fig.draw_without_rendering()
        for ax in fig.axes:
            boxes = [t.get_window_extent() for t in ax.texts if isinstance(t, Annotation)]
            for i, box in enumerate(boxes):
                assert box.count_overlaps(boxes[i + 1 :]) == 0, key
                assert ax.bbox.count_contains(box.corners()) == 4, key


def test_panels_show_the_same_area(maps: dict[str, Figure]) -> None:
    normal, rush = maps["map_rush_hour"].axes
    assert normal.get_xlim() == pytest.approx(rush.get_xlim())
    assert normal.get_ylim() == pytest.approx(rush.get_ylim())


def test_maps_work_without_road_shapes(cases: pd.DataFrame, network: RoadNetwork) -> None:
    """Missing geometry and border files: straight roads, no outline."""
    worst = cases[cases["case"] == "gbfs_worst"]
    [ax] = build_maps(worst, network, {}, ())["map_gbfs_worst"].axes
    assert [len(line) for line in _route_lines(ax, "GBFS", 5.0)] == [2, 2, 2, 2]
