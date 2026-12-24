"""Plotly figures for the app: the map and the comparison charts.

No Streamlit import: figures are built from plain data and unit-tested on their dict form.

The map is a plain ``go.Scatter`` plot with x = lon and y = lat, so it works offline (no tiles,
spec §2). Lines are batched, one trace per style with ``None`` between lines, so the figure
has about ten traces whatever the number of roads.
"""

import math
from collections.abc import Collection, Iterable, Mapping, Sequence

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from kosovo_route_finder.config import (
    ALGORITHM_COLORS,
    CLOSED_COLOR,
    CURRENT_COLOR,
    EXPLORED_COLOR,
    FRONTIER_COLOR,
    NO_TRAFFIC_COLOR,
    TRAFFIC_COLORS,
)
from kosovo_route_finder.display import ALGORITHM_ORDER, NO_VALUE, road_label
from kosovo_route_finder.enums import CostMode, Scenario, TrafficLevel
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.mapdata import Point, Shape, road_shape
from kosovo_route_finder.result import SearchResult, TraceStep
from kosovo_route_finder.traffic import traffic_level

#: Latitude the map is centred on; sets the aspect ratio below.
MAP_LAT = 42.6
#: A degree of longitude is shorter than a degree of latitude here, so y is stretched by
#: 1 / cos(lat) to make a km the same length on both axes.
MAP_SCALE_RATIO = 1 / math.cos(math.radians(MAP_LAT))
MAP_HEIGHT = 650
CHART_HEIGHT = 300

BORDER_COLOR = "#bdbdbd"
CITY_COLOR = "#424242"
ENDPOINT_COLOR = "#212121"
TEXT_COLOR = "#191919"
BASELINE_COLOR = "#c2c2c2"
ROAD_WIDTH = 2
ROUTE_WIDTH = 6
#: Extra width of each route below another, so routes on the same roads all stay visible.
ROUTE_WIDTH_STEP = 4

TRAFFIC_NAMES: Mapping[TrafficLevel, str] = {
    TrafficLevel.LOW: "Low traffic",
    TrafficLevel.MEDIUM: "Medium traffic",
    TrafficLevel.HIGH: "High traffic",
}


def _lines(shapes: Iterable[Shape]) -> tuple[list[float | None], list[float | None]]:
    """x and y lists for one trace drawing several lines, separated by ``None``."""
    xs: list[float | None] = []
    ys: list[float | None] = []
    for shape in shapes:
        xs.extend([p[0] for p in shape] + [None])
        ys.extend([p[1] for p in shape] + [None])
    return xs, ys


def _line_trace(
    shapes: Iterable[Shape],
    *,
    name: str,
    color: str,
    width: float,
    dash: str = "solid",
    legend: bool = True,
) -> go.Scatter:
    xs, ys = _lines(shapes)
    return go.Scatter(
        x=xs,
        y=ys,
        mode="lines",
        name=name,
        line={"color": color, "width": width, "dash": dash},
        hoverinfo="skip",
        showlegend=legend,
    )


def _point_trace(
    points: Sequence[Point],
    *,
    name: str,
    marker: Mapping[str, object],
    texts: Sequence[str] | None = None,
    mode: str = "markers",
    legend: bool = False,
    labels: Sequence[str] | None = None,
) -> go.Scatter:
    """Markers with ``texts`` as hover; without ``texts`` they don't react to the mouse."""
    return go.Scatter(
        x=[p[0] for p in points],
        y=[p[1] for p in points],
        mode=mode,
        name=name,
        marker=dict(marker),
        text=list(labels) if labels is not None else None,
        textposition="top center",
        hovertext=list(texts) if texts is not None else None,
        hoverinfo="text" if texts is not None else "skip",
        showlegend=legend,
    )


def _step_traces(step: TraceStep, network: RoadNetwork) -> list[go.Scatter]:
    """The current, explored and frontier cities of one step, always as three traces.

    An RBFS city can be explored and in the frontier: the ring is drawn around the grey disc.
    """
    explored = [cid for cid in step.explored if cid != step.current]
    layers: list[tuple[str, Sequence[str], dict[str, object]]] = [
        ("Current", [step.current], {"size": 22, "color": CURRENT_COLOR}),
        ("Explored", explored, {"size": 14, "color": EXPLORED_COLOR}),
        (
            "Frontier",
            step.frontier,
            {"size": 18, "color": FRONTIER_COLOR, "symbol": "circle-open", "line": {"width": 3}},
        ),
    ]
    traces = []
    for name, ids, marker in layers:
        points = [(network.cities[c].lon, network.cities[c].lat) for c in ids]
        trace = _point_trace(points, name=name, marker=marker, legend=True)
        if not points:
            # Plotly hides a trace without points; one blank point keeps its legend entry.
            trace.update(x=[None], y=[None])
        traces.append(trace)
    return traces


def build_map(
    network: RoadNetwork,
    geometry: Mapping[str, Shape],
    border: Sequence[Shape],
    *,
    mode: CostMode,
    scenario: Scenario,
    closed: Collection[str] = (),
    routes: Mapping[str, SearchResult] | None = None,
    start: str | None = None,
    goal: str | None = None,
    step: TraceStep | None = None,
    city_info: Mapping[str, str] | None = None,
) -> go.Figure:
    """The route map: border, roads (traffic colours in time mode), closed roads, cities, the
    start and goal, and one line per found route in its algorithm's colour.

    ``routes`` maps algorithm name -> result, one or up to four. ``step`` adds the explored,
    frontier and current cities of one trace step. ``city_info`` replaces the hover text of the
    cities (city id -> text, from ``display.city_info``).
    """
    cities = network.cities
    closed_ids = frozenset(closed)
    traffic_on = mode is CostMode.TIME and scenario is not Scenario.NO_TRAFFIC
    fig = go.Figure()

    # 1. Border.
    if border:
        fig.add_trace(_line_trace(border, name="Border", color=BORDER_COLOR, width=1, legend=False))

    # 2. Open roads, one trace per colour group; 3. one hover point per road.
    groups: dict[TrafficLevel | None, list[Shape]] = {}
    hover_points: list[Point] = []
    hover_texts: list[str] = []
    for road_id in sorted(network.roads):
        if road_id in closed_ids:
            continue
        road = network.roads[road_id]
        shape = road_shape(road, geometry, cities)
        level = traffic_level(road.base_traffic, road.endpoints, scenario) if traffic_on else None
        groups.setdefault(level, []).append(shape)
        hover_points.append(shape[len(shape) // 2])
        label = road_label(road, cities)
        hover_texts.append(label if level is None else f"{label}<br>{TRAFFIC_NAMES[level]}")
    if None in groups:
        fig.add_trace(
            _line_trace(groups[None], name="Roads", color=NO_TRAFFIC_COLOR, width=ROAD_WIDTH)
        )
    for level in TrafficLevel:
        if level in groups:
            fig.add_trace(
                _line_trace(
                    groups[level],
                    name=TRAFFIC_NAMES[level],
                    color=TRAFFIC_COLORS[level],
                    width=ROAD_WIDTH,
                )
            )
    if hover_points:
        fig.add_trace(
            _point_trace(
                hover_points,
                name="Road info",
                texts=hover_texts,
                marker={"size": 10, "color": "rgba(0,0,0,0)"},
            )
        )

    # 4. Closed roads.
    closed_shapes = [
        road_shape(network.roads[rid], geometry, cities)
        for rid in sorted(closed_ids)
        if rid in network.roads
    ]
    if closed_shapes:
        fig.add_trace(
            _line_trace(
                closed_shapes, name="Closed", color=CLOSED_COLOR, width=ROAD_WIDTH, dash="dash"
            )
        )

    # 5. Routes: the road actually used between each pair of cities (parallel roads: D-023).
    # GBFS is on top; each route below is wider, since routes often share roads. Results without
    # roads (not found, or start == goal) have nothing to draw.
    routes = routes or {}
    drawn = [name for name in ALGORITHM_ORDER if name in routes and routes[name].path_roads]
    for depth, name in reversed(list(enumerate(drawn))):
        shapes = [
            road_shape(network.roads[rid], geometry, cities) for rid in routes[name].path_roads
        ]
        fig.add_trace(
            _line_trace(
                shapes,
                name=f"{name} route",
                color=ALGORITHM_COLORS[name],
                width=ROUTE_WIDTH + ROUTE_WIDTH_STEP * depth,
            )
        )

    # 6. The replayed step, below the cities so it never covers a name.
    if step is not None:
        fig.add_traces(_step_traces(step, network))

    # 7. Cities.
    info = {cid: city.name for cid, city in cities.items()} | dict(city_info or {})
    ids = sorted(cities)
    names = [cities[c].name for c in ids]
    fig.add_trace(
        _point_trace(
            [(cities[c].lon, cities[c].lat) for c in ids],
            name="Cities",
            texts=[info[c] for c in ids],
            labels=names,
            mode="markers+text",
            marker={"size": 8, "color": CITY_COLOR},
        )
    )

    # 8. Start and goal.
    for cid, label, symbol in ((start, "Start", "circle"), (goal, "Destination", "star")):
        if cid is None:
            continue
        city = cities[cid]
        fig.add_trace(
            _point_trace(
                [(city.lon, city.lat)],
                name=label,
                texts=[f"{label}: {info[cid]}"],
                legend=True,
                marker={
                    "size": 16,
                    "color": ENDPOINT_COLOR,
                    "symbol": symbol,
                    "line": {"color": "white", "width": 2},
                },
            )
        )

    fig.update_layout(
        height=MAP_HEIGHT,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        plot_bgcolor="white",
        paper_bgcolor="white",
        dragmode="pan",
        uirevision=f"{start}-{goal}",  # keep the zoom until other cities are chosen
        legend={"x": 0.01, "y": 0.99, "bgcolor": "rgba(255,255,255,0.85)"},
        xaxis={"visible": False},
        yaxis={"visible": False, "scaleanchor": "x", "scaleratio": MAP_SCALE_RATIO},
    )
    return fig


def build_charts(results: Mapping[str, SearchResult]) -> go.Figure:
    """Three bar charts side by side: cities expanded, max memory and route cost.

    One bar per algorithm, in its colour. Every bar carries its value, because RBFS can expand
    thousands of cities and leave the other bars almost flat (the axis stays linear and starts at
    zero, so the lengths are honest). Runtime is left out: it changes from run to run.
    """
    names = list(ALGORITHM_ORDER)
    rows = [results[name] for name in names]
    unit = "km" if rows[0].mode is CostMode.DISTANCE else "min"
    panels: list[tuple[str, str, list[float], list[str]]] = [
        (
            "Cities expanded",
            "cities",
            [r.nodes_expanded for r in rows],
            [f"{r.nodes_expanded:,}" for r in rows],
        ),
        (
            "Max memory (cities)",
            "cities",
            [r.max_memory for r in rows],
            [f"{r.max_memory:,}" for r in rows],
        ),
        (
            f"Route cost ({unit})",
            unit,
            [r.path_cost if r.found else 0 for r in rows],
            [f"{r.path_cost:,.1f}" if r.found else NO_VALUE for r in rows],
        ),
    ]
    fig = make_subplots(rows=1, cols=len(panels), subplot_titles=[title for title, *_ in panels])
    for column, (title, noun, values, labels) in enumerate(panels, start=1):
        fig.add_trace(
            go.Bar(
                x=names,
                y=values,
                name=title,
                width=0.32,
                marker={"color": [ALGORITHM_COLORS[n] for n in names], "cornerradius": 4},
                text=labels,
                textposition="outside",
                constraintext="none",  # or Plotly shrinks long labels to the bar's width
                cliponaxis=False,
                hovertext=[
                    f"{name}: {label} {noun}" if label != NO_VALUE else f"{name}: no route"
                    for name, label in zip(names, labels, strict=True)
                ],
                hoverinfo="text",
            ),
            row=1,
            col=column,
        )
        # Every bar has its value, so the axis needs no ticks; the headroom is for the labels.
        fig.update_yaxes(range=[0, max(*values, 1) * 1.15], visible=False, row=1, col=column)
    fig.update_xaxes(showgrid=False, showline=True, linecolor=BASELINE_COLOR, fixedrange=True)
    fig.update_yaxes(fixedrange=True)
    fig.update_layout(
        height=CHART_HEIGHT,
        margin={"l": 0, "r": 0, "t": 40, "b": 30},
        plot_bgcolor="white",
        paper_bgcolor="white",
        font={"color": TEXT_COLOR, "size": 14},
        showlegend=False,
    )
    return fig
