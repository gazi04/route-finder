"""Plotly figures for the app (Phase 4: the map). No Streamlit import: figures are built from
plain data and unit-tested on their dict form.

The map is a plain ``go.Scatter`` plot with x = lon and y = lat, so it works offline (no tiles,
spec §2). Lines are batched, one trace per style with ``None`` between lines, so the figure
has about ten traces whatever the number of roads.
"""

import math
from collections.abc import Collection, Iterable, Mapping, Sequence

import plotly.graph_objects as go

from kosovo_route_finder.config import (
    ALGORITHM_COLORS,
    CLOSED_COLOR,
    NO_TRAFFIC_COLOR,
    TRAFFIC_COLORS,
)
from kosovo_route_finder.display import road_label
from kosovo_route_finder.enums import CostMode, Scenario, TrafficLevel
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.mapdata import Point, Shape, road_shape
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.traffic import traffic_level

#: Latitude the map is centred on; sets the aspect ratio below.
MAP_LAT = 42.6
#: A degree of longitude is shorter than a degree of latitude here, so y is stretched by
#: 1 / cos(lat) to make a km the same length on both axes.
MAP_SCALE_RATIO = 1 / math.cos(math.radians(MAP_LAT))
MAP_HEIGHT = 650

BORDER_COLOR = "#bdbdbd"
CITY_COLOR = "#424242"
ENDPOINT_COLOR = "#212121"
ROAD_WIDTH = 2
ROUTE_WIDTH = 6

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
    texts: Sequence[str],
    marker: Mapping[str, object],
    mode: str = "markers",
    legend: bool = False,
    labels: Sequence[str] | None = None,
) -> go.Scatter:
    return go.Scatter(
        x=[p[0] for p in points],
        y=[p[1] for p in points],
        mode=mode,
        name=name,
        marker=dict(marker),
        text=list(labels) if labels is not None else None,
        textposition="top center",
        hovertext=list(texts),
        hoverinfo="text",
        showlegend=legend,
    )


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
) -> go.Figure:
    """The route map: border, roads (traffic colours in time mode), closed roads, cities, the
    start and goal, and one line per found route in its algorithm's colour.

    ``routes`` maps algorithm name -> result (Phase 4 passes one, Phase 5 up to four).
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
    for name, result in (routes or {}).items():
        if not result.path_roads:  # not found, or start == goal (nothing to draw)
            continue
        shapes = [road_shape(network.roads[rid], geometry, cities) for rid in result.path_roads]
        fig.add_trace(
            _line_trace(
                shapes, name=f"{name} route", color=ALGORITHM_COLORS[name], width=ROUTE_WIDTH
            )
        )

    # 6. Cities.
    ids = sorted(cities)
    names = [cities[c].name for c in ids]
    fig.add_trace(
        _point_trace(
            [(cities[c].lon, cities[c].lat) for c in ids],
            name="Cities",
            texts=names,
            labels=names,
            mode="markers+text",
            marker={"size": 8, "color": CITY_COLOR},
        )
    )

    # 7. Start and goal.
    for cid, label, symbol in ((start, "Start", "circle"), (goal, "Destination", "star")):
        if cid is None:
            continue
        city = cities[cid]
        fig.add_trace(
            _point_trace(
                [(city.lon, city.lat)],
                name=label,
                texts=[f"{label}: {city.name}"],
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
        uirevision="map",  # keep the user's zoom when the app reruns
        legend={"x": 0.01, "y": 0.99, "bgcolor": "rgba(255,255,255,0.85)"},
        xaxis={"visible": False},
        yaxis={"visible": False, "scaleanchor": "x", "scaleratio": MAP_SCALE_RATIO},
    )
    return fig
