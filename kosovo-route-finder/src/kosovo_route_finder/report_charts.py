"""The report's charts and route maps as PNG files: matplotlib, Albanian labels.

Each function takes a table of ``experiments`` and returns a figure as wide as the text of a Word
page. Titles are left to the report's captions. Figures are built without ``pyplot``, so nothing
needs a display. Every algorithm has its colour and also its own marker, line style or hatch: the
charts must work in a grey print, and red and green look alike to many readers.
"""

import itertools
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patheffects import withStroke
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
from matplotlib.transforms import Bbox

from kosovo_route_finder.config import ALGORITHM_COLORS
from kosovo_route_finder.display import ALGORITHM_ORDER
from kosovo_route_finder.enums import CostMode
from kosovo_route_finder.experiments import CONFIGS, EXTRA_BANDS, ROUTE_SEPARATOR
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.mapdata import Shape, road_shape
from kosovo_route_finder.report_labels import CHART_LABELS, COLUMN_LABELS, CONFIG_LABELS, number
from kosovo_route_finder.viz import MAP_SCALE_RATIO

#: Inches; the text width of an A4 page with 2.5 cm margins.
WIDTH = 6.3
DPI = 300

TEXT_COLOR = "#262626"
MUTED_COLOR = "#595959"
GRID_COLOR = "#e3e3e3"
AXIS_COLOR = "#bdbdbd"

#: Applied while a figure is built and saved; matplotlib's own settings stay untouched.
_STYLE = {
    "font.family": "DejaVu Sans",  # ships with matplotlib, has ë and ç
    "font.size": 8,
    "text.color": TEXT_COLOR,
    "axes.labelcolor": TEXT_COLOR,
    "axes.labelsize": 8,
    "axes.titlesize": 8.5,
    "axes.titleweight": "bold",
    "axes.edgecolor": AXIS_COLOR,
    "axes.linewidth": 0.6,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.axisbelow": True,
    "grid.color": GRID_COLOR,
    "grid.linewidth": 0.6,
    "xtick.color": MUTED_COLOR,
    "ytick.color": MUTED_COLOR,
    "xtick.labelcolor": TEXT_COLOR,
    "ytick.labelcolor": TEXT_COLOR,
    "xtick.major.width": 0.6,
    "ytick.major.width": 0,
    "legend.frameon": False,
    "legend.fontsize": 8,
    "hatch.linewidth": 0.8,
}


class Mark(NamedTuple):
    """How an algorithm looks besides its colour."""

    marker: str
    line: str
    hatch: str


MARKS: Mapping[str, Mark] = MappingProxyType(
    {
        "GBFS": Mark("o", "-", ""),
        "A*": Mark("s", "--", "...."),
        "RBFS": Mark("^", "-.", "xxxx"),
        "BFS": Mark("D", ":", "////"),
    }
)

#: Optimal routes in light grey, then GBFS's red from light to dark: the darker, the worse. The
#: steps are far enough apart to stay visible in a grey print.
BAND_COLORS: Mapping[str, str] = MappingProxyType(
    dict(
        zip(
            ("optimal", *EXTRA_BANDS),
            ("#ececec", "#f6bdb5", "#ea8c82", "#cb4339", "#8f1716", "#3d0808"),
            strict=True,
        )
    )
)
#: Bands light enough for dark text.
_LIGHT_BANDS = ("optimal", "worse_0_10", "worse_10_25")
#: A band below this share (%) has no room for its number; the table has it.
MIN_LABELLED_SHARE = 4.0
#: Points between the centres of two labels.
MIN_LABEL_GAP = 9.0


# --- helpers --------------------------------------------------------------------------------------
def _figure(height: float) -> Figure:
    return Figure(figsize=(WIDTH, height), dpi=DPI, layout="constrained")


def _tick_text(value: float) -> str:
    """``1 000``, ``1`` or ``0,01``: only the decimals a power of ten needs."""
    return number(value, max(0, -math.floor(math.log10(value) + 1e-9)))


def _log_axis(ax: Axes, axis: str, ticks: Sequence[float]) -> None:
    """A log axis with plain numbers at the given powers of ten and no minor ticks."""
    getattr(ax, f"set_{axis}scale")("log")
    target = getattr(ax, f"{axis}axis")
    target.set_major_locator(FixedLocator(ticks))
    target.set_minor_locator(NullLocator())
    target.set_major_formatter(FuncFormatter(lambda value, _: _tick_text(value)))


def _label_line_ends(fig: Figure, ax: Axes, ends: Sequence[tuple[str, float]]) -> None:
    """Write each line's last value next to its end, moved apart where two would overlap."""
    fig.draw_without_rendering()  # settles the layout, so data can be turned into points
    points_per_pixel = 72 / fig.dpi
    last = -math.inf
    shifts: list[tuple[str, float, float]] = []
    for x, y in sorted(ends, key=lambda end: end[1]):
        position = ax.transData.transform((0, y))[1] * points_per_pixel
        placed = max(position, last + MIN_LABEL_GAP)
        if shifts and placed > position:  # share the move between the two labels
            back = (placed - position) / 2
            previous = shifts[-1]
            shifts[-1] = (previous[0], previous[1], previous[2] - back)
            placed -= back
        shifts.append((x, y, placed - position))
        last = placed
    for x, y, shift in shifts:
        ax.annotate(
            number(y, 1),
            (x, y),
            xytext=(7, shift),
            textcoords="offset points",
            va="center",
            fontsize=7.5,
        )


def _spread_figure(
    table: pd.DataFrame,
    median: str,
    mean: str,
    title: str,
    *,
    decimals: int,
) -> Figure:
    """One panel per configuration: each algorithm's median (filled) joined to its mean (hollow).

    Dots, not bars: the axis is logarithmic, and a bar's length would mean nothing on it.
    """
    fig = _figure(3.9)
    # From the data, with room for the labels: runtimes differ from computer to computer.
    values = [float(value) for column in (median, mean) for value in table[column]]
    left, right = 0.3 * min(values), 5 * max(values)
    powers = range(math.ceil(math.log10(left)), math.floor(math.log10(right)) + 1)
    ticks = [10.0**power for power in powers]
    axes = fig.subplots(2, 2, sharex=True, sharey=True).flat
    for ax, (config, label) in zip(axes, CONFIG_LABELS.items(), strict=True):
        rows = table[table["config"] == config].set_index("algorithm")
        medians, means = rows[median].astype(float), rows[mean].astype(float)
        for y, name in enumerate(ALGORITHM_ORDER):
            low, high = medians[name], means[name]
            color, marker = ALGORITHM_COLORS[name], MARKS[name].marker
            ax.plot([low, high], [y, y], color=color, linewidth=1.4, zorder=2)
            ax.plot(low, y, marker, color=color, markersize=6.5, zorder=3)
            ax.plot(
                high, y, marker, color=color, markerfacecolor="white", markersize=6.5, zorder=2.5
            )
            for value, side in ((min(low, high), -1), (max(low, high), 1)):
                ax.annotate(
                    number(value, decimals),
                    (value, y),
                    xytext=(6.5 * side, 0),
                    textcoords="offset points",
                    ha="right" if side < 0 else "left",
                    va="center",
                    fontsize=7.5,
                )
        ax.set_title(label, loc="left")
        ax.grid(axis="x")
        ax.set_yticks(range(len(ALGORITHM_ORDER)), ALGORITHM_ORDER)
        ax.set_ylim(len(ALGORITHM_ORDER) - 0.45, -0.55)  # the first algorithm on top
        _log_axis(ax, "x", ticks)
        ax.set_xlim(left, right)
    fig.supxlabel(f"{title}, {CHART_LABELS['log_scale']}", fontsize=8)
    keys = [
        Line2D([], [], linestyle="", marker="o", color=MUTED_COLOR, markersize=6.5),
        Line2D(
            [],
            [],
            linestyle="",
            marker="o",
            color=MUTED_COLOR,
            markerfacecolor="white",
            markersize=6.5,
        ),
    ]
    names = [CHART_LABELS["median"], CHART_LABELS["mean"]]
    fig.legend(keys, names, loc="outside upper right", ncols=2)
    return fig


def _hops_figure(
    hops: pd.DataFrame, config: str, column: str, title: str, ticks: Sequence[float] | None = None
) -> Figure:
    """One line per algorithm over the distance between the cities; log axis if ``ticks``."""
    fig = _figure(3.1)
    ax = fig.subplots()
    in_config = hops[hops["config"] == config]
    ends: list[tuple[str, float]] = []
    for name in ALGORITHM_ORDER:
        rows = in_config[in_config["algorithm"] == name]
        mark = MARKS[name]
        ax.plot(
            rows["hops"],
            rows[column],
            color=ALGORITHM_COLORS[name],
            linestyle=mark.line,
            linewidth=1.6,
            marker=mark.marker,
            markersize=6,
            markeredgecolor="white",
            markeredgewidth=0.8,
            label=name,
        )
        ends.append((rows["hops"].iloc[-1], float(rows[column].iloc[-1])))
    ax.grid(axis="y")
    ax.set_xlabel(COLUMN_LABELS["hops"])
    if ticks is None:
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: number(value)))
        ax.set_ylabel(title)
    else:
        _log_axis(ax, "y", ticks)
        ax.set_ylabel(f"{title},\n{CHART_LABELS['log_scale']}")
    fig.legend(loc="outside upper left", ncols=len(ALGORITHM_ORDER), handlelength=3.2)
    _label_line_ends(fig, ax, ends)
    return fig


# --- charts ---------------------------------------------------------------------------------------
def expansions_chart(summary: pd.DataFrame) -> Figure:
    """Median and mean cities expanded, per configuration and algorithm."""
    return _spread_figure(
        summary,
        "expanded_median",
        "expanded_mean",
        COLUMN_LABELS["nodes_expanded"],
        decimals=1,
    )


def runtime_chart(runtime: pd.DataFrame) -> Figure:
    """Median and mean runtime, per configuration and algorithm."""
    return _spread_figure(
        runtime,
        "runtime_ms_median",
        "runtime_ms_mean",
        CHART_LABELS["runtime"],
        decimals=3,
    )


def non_optimal_chart(summary: pd.DataFrame) -> Figure:
    """How often GBFS and BFS miss the best route. A* and RBFS never do, so they aren't drawn."""
    fig = _figure(2.8)
    ax = fig.subplots()
    names, width = ("GBFS", "BFS"), 0.3
    for i, name in enumerate(names):
        rows = summary[summary["algorithm"] == name].set_index("config")
        values = [float(v) for v in rows.loc[list(CONFIG_LABELS), "non_optimal_pct"]]
        bars = ax.bar(
            [x + (i - 0.5) * (width + 0.02) for x in range(len(CONFIG_LABELS))],
            values,
            width,
            color=ALGORITHM_COLORS[name],
            hatch=MARKS[name].hatch,
            edgecolor="white",
            linewidth=0,
            label=name,
        )
        ax.bar_label(bars, [number(v, 1) for v in values], padding=2, fontsize=8)
    # On two lines, or neighbouring labels run into each other.
    labels = [label.replace(", ", ",\n") for label in CONFIG_LABELS.values()]
    ax.set_xticks(range(len(labels)), labels)
    ax.tick_params(axis="x", length=0)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: number(value)))
    ax.set_ylabel(COLUMN_LABELS["non_optimal_pct"])
    ax.grid(axis="y")
    fig.legend(loc="outside upper left", ncols=2)
    return fig


def extra_cost_chart(summary: pd.DataFrame) -> Figure:
    """How far GBFS's routes are from the best ones: a share of the pairs per band."""
    fig = _figure(2.7)
    ax = fig.subplots()
    rows = summary[summary["algorithm"] == "GBFS"].set_index("config").loc[list(CONFIG_LABELS)]
    left = [0.0] * len(rows)
    for band, color in BAND_COLORS.items():
        shares = list(100 * rows[band] / rows["pairs"])
        bars = ax.barh(
            range(len(rows)),
            shares,
            0.55,
            left=left,
            color=color,
            edgecolor="white",
            linewidth=0.8,
            label=COLUMN_LABELS[band],
        )
        ax.bar_label(
            bars,
            [number(s, 0) if s >= MIN_LABELLED_SHARE else "" for s in shares],
            label_type="center",
            color=TEXT_COLOR if band in _LIGHT_BANDS else "white",
            fontsize=8,
        )
        left = [a + b for a, b in zip(left, shares, strict=True)]
    ax.set_yticks(range(len(rows)), list(CONFIG_LABELS.values()))
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel(CHART_LABELS["pairs_pct"])
    ax.grid(axis="x")
    fig.legend(
        loc="outside upper left", ncols=len(BAND_COLORS), handlelength=1.2, columnspacing=1.2
    )
    return fig


def memory_by_hops_chart(hops: pd.DataFrame) -> Figure:
    """Mean of the most cities held in memory, by how far apart the cities are, in rush hour."""
    return _hops_figure(hops, "time_rush_hour", "memory_mean", COLUMN_LABELS["memory_mean"])


def expansions_by_hops_chart(hops: pd.DataFrame) -> Figure:
    """Mean cities expanded, by how far apart the cities are, in rush hour."""
    return _hops_figure(
        hops,
        "time_rush_hour",
        "expanded_mean",
        COLUMN_LABELS["expanded_mean"],
        ticks=(1, 10, 100, 1000),
    )


def build_charts(
    summary: pd.DataFrame, runtime: pd.DataFrame, hops: pd.DataFrame
) -> dict[str, Figure]:
    """Every chart by file name (without ``.png``), in report order."""
    with mpl.rc_context(_STYLE):
        return {
            "non_optimal": non_optimal_chart(summary),
            "extra_cost": extra_cost_chart(summary),
            "expansions": expansions_chart(summary),
            "expansions_by_hops": expansions_by_hops_chart(hops),
            "memory_by_hops": memory_by_hops_chart(hops),
            "runtime": runtime_chart(runtime),
        }


# --- route maps -----------------------------------------------------------------------------------
#: The two routes each case compares: the first is drawn wide, the second dashed on top of it, so
#: both stay visible where they use the same road.
CASE_ROUTES: Mapping[str, tuple[str, str]] = MappingProxyType(
    {
        "gbfs_worst": ("GBFS", "A*"),
        "rush_hour": ("GBFS", "A*"),
        "rbfs_repeats": ("RBFS", "A*"),
        "bfs_longer": ("BFS", "A*"),
        "gbfs_best": ("GBFS", "A*"),
    }
)
#: Panels of a case, as ``cases_table`` roles; every other case has only its own search.
_CASE_PANELS: Mapping[str, tuple[str, ...]] = MappingProxyType({"rush_hour": ("before", "case")})

#: Degrees shown around the routes, about 6 to 8 km.
MAP_MARGIN = 0.07

#: Where a city's name can go around its dot, best first: offset in points, alignment.
_NAME_PLACES = (
    (6, 0, "left", "center"),
    (-6, 0, "right", "center"),
    (0, 7, "center", "bottom"),
    (0, -7, "center", "top"),
    (5, 5, "left", "bottom"),
    (-5, 5, "right", "bottom"),
    (5, -5, "left", "top"),
    (-5, -5, "right", "top"),
)


def _place_names(ax: Axes, points: Mapping[str, tuple[float, float]], lines: list[Shape]) -> None:
    """Write each city's name at the free place next to its dot that covers the least.

    Counts the route points and dots a name would cover; covering another name or leaving the map
    is much worse.
    """
    to_pixels = ax.transData.transform
    # A stored shape has few points on a straight stretch, so walk along it in small steps.
    drawn = [
        point
        for line in lines
        for a, b in itertools.pairwise(to_pixels(line))
        for point in np.linspace(a, b, max(2, int(np.hypot(*(b - a)) / 10)))
    ]
    covered = np.array([*drawn, *to_pixels(list(points.values()))])
    style = {
        "textcoords": "offset points",
        "fontsize": 8,
        "zorder": 6,
        "path_effects": [withStroke(linewidth=2.2, foreground="white")],
    }
    taken: list[Bbox] = []
    for name, point in points.items():
        options = []
        for order, (dx, dy, ha, va) in enumerate(_NAME_PLACES):
            text = ax.annotate(name, point, (dx, dy), ha=ha, va=va, **style)
            box = text.get_window_extent()
            outside = ax.bbox.count_contains(box.corners()) < 4
            cost = box.count_contains(covered) + 1000 * (box.count_overlaps(taken) + outside)
            options.append((cost, order, text, box))
        _, best, _, box = min(options, key=lambda option: option[:2])
        for _, order, text, _ in options:
            if order != best:
                text.remove()
        taken.append(box)


def _map_panel(
    ax: Axes,
    rows: pd.DataFrame,
    algorithms: tuple[str, str],
    network: RoadNetwork,
    geometry: Mapping[str, Shape],
    border: Sequence[Shape],
    legend_columns: int,
) -> tuple[dict[str, tuple[float, float]], list[Shape]]:
    """Draw one map; return the named cities and the route lines, to place the names later."""
    for ring in border:
        ax.plot(*zip(*ring, strict=True), color=AXIS_COLOR, linewidth=0.8, zorder=1)
    for road in network.roads.values():
        shape = road_shape(road, geometry, network.cities)
        ax.plot(*zip(*shape, strict=True), color="#d0d0d0", linewidth=0.8, zorder=1)
    cities = network.cities.values()
    ax.plot([c.lon for c in cities], [c.lat for c in cities], "o", color="#9e9e9e", markersize=2.5)

    results = {row["algorithm"]: row for row in rows.to_dict("records")}
    named: dict[str, tuple[float, float]] = {}
    routes: list[Shape] = []
    config = rows["config"].iloc[0]
    distance = CONFIGS[config][0] is CostMode.DISTANCE
    by_name = {city.name: (city.lon, city.lat) for city in cities}
    for name, width, style in zip(algorithms, (5.0, 1.8), ("-", (0, (3, 1.2))), strict=True):
        row = results[name]
        cost = f"{number(row['path_km'], 1)} km" if distance else ""
        cost = cost or f"{number(row['path_minutes'], 1)} min"
        work = f"{number(row['nodes_expanded'])} {COLUMN_LABELS['nodes_expanded'].lower()}"
        shapes = [
            road_shape(network.roads[road], geometry, network.cities)
            for road in row["path_roads"].split(ROUTE_SEPARATOR)
        ]
        # A white edge keeps the dashes visible on top of the wide line.
        edge = [withStroke(linewidth=width + 1.4, foreground="white")]
        for i, shape in enumerate(shapes):
            ax.plot(
                *zip(*shape, strict=True),
                color=ALGORITHM_COLORS[name],
                linewidth=width,
                linestyle=style,
                path_effects=edge,
                solid_capstyle="round",
                zorder=3,
                label=None if i else f"{name}: {cost}, {work}",
            )
        routes += shapes
        named |= {city: by_name[city] for city in row["route"].split(ROUTE_SEPARATOR)}
    first = results[algorithms[0]]
    start, goal = (network.cities[first[end]] for end in ("start", "goal"))
    dot = {"color": TEXT_COLOR, "markeredgecolor": "white", "linestyle": "", "zorder": 5}
    ax.plot(*zip(*named.values(), strict=True), marker="o", markersize=5, **dot)
    for city, marker, size, end in ((start, "o", 9, "start"), (goal, "*", 13, "goal")):
        ax.plot(city.lon, city.lat, marker=marker, markersize=size, label=COLUMN_LABELS[end], **dot)
    ax.set_title(CONFIG_LABELS[config], loc="left")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.spines[:].set_visible(True)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 0), handlelength=3.2, ncols=legend_columns)
    return named, routes


def case_map(
    cases: pd.DataFrame,
    key: str,
    network: RoadNetwork,
    geometry: Mapping[str, Shape],
    border: Sequence[Shape],
) -> Figure:
    """The map of one case of ``experiments.cases_table``: two routes and what each cost."""
    roles = _CASE_PANELS.get(key, ("case",))
    fig = _figure(4.2)
    panels = []
    legend_columns = 2 if len(roles) == 1 else 1
    for ax, role in zip(fig.subplots(1, len(roles), squeeze=False).flat, roles, strict=True):
        rows = cases[(cases["case"] == key) & (cases["role"] == role)]
        routes = CASE_ROUTES[key]
        drawn = _map_panel(ax, rows, routes, network, geometry, border, legend_columns)
        panels.append((ax, *drawn))
    # Every panel shows the same part of the country: all the routes, with some room around them.
    lon, lat = np.array([point for *_, lines in panels for line in lines for point in line]).T
    for ax, *_ in panels:
        ax.set_xlim(lon.min() - MAP_MARGIN, lon.max() + MAP_MARGIN, auto=True)
        ax.set_ylim(lat.min() - MAP_MARGIN, lat.max() + MAP_MARGIN, auto=True)
        # "datalim": show more of the country if the panel is wider or taller than the routes
        # (with ``auto``, or matplotlib logs a message about each change).
        ax.set_aspect(MAP_SCALE_RATIO, adjustable="datalim")
    fig.draw_without_rendering()  # settles the layout, so the names can be measured
    for ax, named, routes in panels:
        _place_names(ax, named, routes)
    return fig


def build_maps(
    cases: pd.DataFrame,
    network: RoadNetwork,
    geometry: Mapping[str, Shape],
    border: Sequence[Shape],
) -> dict[str, Figure]:
    """One map per case by file name (without ``.png``), in the order of ``cases``."""
    with mpl.rc_context(_STYLE):
        return {
            f"map_{key}": case_map(cases, key, network, geometry, border)
            for key in cases["case"].unique()
        }


def save_png(fig: Figure, path: Path) -> None:
    """Write the figure. The same figure always gives the same bytes: no version or date inside."""
    with mpl.rc_context(_STYLE):
        fig.savefig(path, dpi=DPI, metadata={"Software": None})
