"""Kosovo Route Finder: the Streamlit page (Phase 4, basic UI).

Run from ``kosovo-route-finder/`` with ``uv run streamlit run app.py``. The page is UI only: it
reads the inputs, calls ``search.run_search`` and draws the result with ``viz`` and ``display``.
Results change only when Search is pressed (D-040); everything shown comes from the last
searched query, so the map and the numbers always belong together.
"""

from collections.abc import Mapping
from typing import NamedTuple

import streamlit as st

from kosovo_route_finder.config import DISTANCE_MODE_MINUTES_SCENARIO
from kosovo_route_finder.display import (
    ALGORITHM_ORDER,
    MODE_LABELS,
    SCENARIO_LABELS,
    city_order,
    closure_options,
    hop_rows,
    metric_values,
    query_caption,
    road_label,
    route_text,
    status_message,
)
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork, load_network
from kosovo_route_finder.mapdata import Shape, load_border, load_road_geometry
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_search
from kosovo_route_finder.viz import build_map

DEFAULT_START = "prishtine"
DEFAULT_GOAL = "prizren"
ATTRIBUTION = (
    "Roads © OpenStreetMap contributors (via OSRM). "
    "Border: geoBoundaries / © OpenStreetMap contributors (CC BY-SA 2.0)."
)


class Query(NamedTuple):
    """Everything a result depends on; plain values, so it is a valid cache key."""

    algorithm: str
    start: str
    goal: str
    mode: CostMode
    scenario: Scenario
    closed: tuple[str, ...]


# --- cached data and searches (shared by every session; all objects are immutable) -------------
@st.cache_resource
def network() -> RoadNetwork:
    return load_network()


@st.cache_resource
def geometry() -> Mapping[str, Shape]:
    return load_road_geometry()


@st.cache_resource
def border() -> tuple[Shape, ...]:
    return load_border()


@st.cache_resource(max_entries=256)
def cached_search(
    algorithm: str, start: str, goal: str, mode: str, scenario: str, closed: tuple[str, ...]
) -> SearchResult:
    """One search per distinct query; ``cache_resource`` avoids copying the trace on reruns."""
    return run_search(network(), algorithm, start, goal, mode, scenario, frozenset(closed))


def search(query: Query) -> SearchResult:
    return cached_search(
        query.algorithm,
        query.start,
        query.goal,
        query.mode.value,
        query.scenario.value,
        query.closed,
    )


# --- inputs -----------------------------------------------------------------------------------
def sidebar(net: RoadNetwork) -> tuple[Query, bool]:
    """Draw the inputs; return the query they describe and whether Search was pressed."""
    cities = net.cities
    order = city_order(cities)
    sb = st.sidebar
    sb.header("Route")
    start = sb.selectbox(
        "Start",
        order,
        index=order.index(DEFAULT_START),
        key="start",
        format_func=lambda c: cities[c].name,
    )
    goal = sb.selectbox(
        "Destination",
        order,
        index=order.index(DEFAULT_GOAL),
        key="goal",
        format_func=lambda c: cities[c].name,
    )
    same = start == goal
    if same:
        sb.error("Pick two different cities.")
    algorithm = sb.radio("Algorithm", ALGORITHM_ORDER, key="algorithm")
    mode = sb.radio("Optimise by", list(CostMode), key="mode", format_func=lambda m: MODE_LABELS[m])
    distance = mode is CostMode.DISTANCE
    scenario = sb.radio(
        "Traffic",
        list(Scenario),
        index=list(Scenario).index(Scenario.NORMAL),
        key="scenario",
        format_func=lambda s: SCENARIO_LABELS[s],
        disabled=distance,
        help="Only used when optimising travel time.",
    )
    closed = sb.multiselect(
        "Close roads",
        closure_options(net),
        key="closed",
        format_func=lambda rid: road_label(net.roads[rid], cities),
    )
    pressed = sb.button("Search", type="primary", disabled=same, key="search")
    query = Query(
        algorithm=algorithm,
        start=start,
        goal=goal,
        mode=CostMode(mode),
        # The hidden traffic choice never changes a distance-mode query (D-018).
        scenario=DISTANCE_MODE_MINUTES_SCENARIO if distance else Scenario(scenario),
        closed=tuple(sorted(closed)),
    )
    return query, pressed and not same


# --- results ----------------------------------------------------------------------------------
def show_result(net: RoadNetwork, query: Query, result: SearchResult) -> None:
    message = status_message(result, net.cities)
    if message:
        st.warning(message)
    if result.found:
        st.markdown(f"**Route:** {route_text(result, net.cities)}")
    for column, (label, value) in zip(st.columns(5), metric_values(result).items(), strict=True):
        column.metric(label, value)
    if result.found:
        st.dataframe(hop_rows(result, net), hide_index=True)
    st.caption(query_caption(query.algorithm, query.mode, query.scenario, len(query.closed)))


def main() -> None:
    st.set_page_config(page_title="Kosovo Route Finder", layout="wide")
    st.title("Kosovo Route Finder: GBFS, A*, RBFS, BFS")
    net = network()
    current, pressed = sidebar(net)
    if pressed:
        st.session_state["query"] = current
    query: Query | None = st.session_state.get("query")

    result = None
    if query is not None:
        if query != current:
            st.info("Inputs changed: press Search to update the result.")
        with st.spinner("Searching…"):
            result = search(query)
    shown = query or current
    figure = build_map(
        net,
        geometry(),
        border(),
        mode=shown.mode,
        scenario=shown.scenario,
        closed=shown.closed,
        routes={query.algorithm: result} if query and result else None,
        start=shown.start,
        goal=shown.goal,
    )
    st.plotly_chart(
        figure, theme=None, key="map", config={"displayModeBar": False, "scrollZoom": True}
    )
    if query is None or result is None:
        st.caption("Pick two cities and press **Search**.")
    else:
        show_result(net, query, result)
    st.caption(ATTRIBUTION)


main()
