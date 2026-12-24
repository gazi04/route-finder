"""Kosovo Route Finder: the Streamlit page.

Run from ``kosovo-route-finder/`` with ``uv run streamlit run app.py``. The page is UI only: it
reads the inputs, calls ``search.run_search`` and draws the result with ``viz`` and ``display``.
Results change only when Search is pressed (D-040); everything shown comes from the last
searched query, so the map and the numbers always belong together.
"""

from collections.abc import Mapping
from typing import NamedTuple

import streamlit as st

from kosovo_route_finder.compare import comparison_rows, explain_all, explain_one, style_table
from kosovo_route_finder.config import DISTANCE_MODE_MINUTES_SCENARIO, MAX_TRACE_STEPS
from kosovo_route_finder.display import (
    ALGORITHM_CHOICES,
    ALGORITHM_ORDER,
    ALL,
    MODE_LABELS,
    NO_VALUE,
    SCENARIO_LABELS,
    city_info,
    city_order,
    closure_options,
    hop_rows,
    metric_values,
    query_caption,
    road_label,
    route_text,
    status_message,
    step_text,
)
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import City, RoadNetwork, load_network
from kosovo_route_finder.mapdata import Shape, load_border, load_road_geometry
from kosovo_route_finder.mapview import load_plotly, route_map
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_search
from kosovo_route_finder.viz import build_charts, build_map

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


def results_for(query: Query) -> dict[str, SearchResult]:
    """Algorithm name -> result: one entry, or all four for "All".

    "All" is four cached searches, so it shares them with the single-algorithm queries.
    """
    names = ALGORITHM_ORDER if query.algorithm == ALL else (query.algorithm,)
    return {
        name: cached_search(
            name, query.start, query.goal, query.mode.value, query.scenario.value, query.closed
        )
        for name in names
    }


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
    algorithm = sb.radio("Algorithm", ALGORITHM_CHOICES, key="algorithm")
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


# --- map and step replay ----------------------------------------------------------------------
def _go_to_step(step_no: int) -> None:
    st.session_state["step"] = step_no


def replay_controls(query: Query, result: SearchResult) -> int:
    """Draw the buttons, the slider and the step's note; return the chosen step (from 1).

    A new result opens on its last recorded step. The step stays where it is on other reruns.
    """
    last = len(result.trace)
    replayed = (query, result.algorithm)
    if st.session_state.get("replayed") != replayed or "step" not in st.session_state:
        st.session_state["replayed"] = replayed
        st.session_state["step"] = last
    step_no: int = st.session_state["step"]
    if last > 1:  # a slider needs two different ends; a cut-off start has a single step
        targets = {
            "First": 1,
            "Previous": max(step_no - 1, 1),
            "Next": min(step_no + 1, last),
            "Last": last,
        }
        for column, (label, target) in zip(st.columns(4), targets.items(), strict=True):
            column.button(
                label,
                key=f"step_{label.lower()}",
                on_click=_go_to_step,
                args=(target,),
                disabled=target == step_no,
                width="stretch",
            )
        st.slider("Step", 1, last, key="step")
    st.markdown(step_text(result, step_no))
    if result.trace_truncated:
        st.caption(
            f"Only the first {MAX_TRACE_STEPS:,} steps are recorded; "
            "the counts cover the whole search."
        )
    return step_no


@st.fragment
def map_with_replay(query: Query, results: Mapping[str, SearchResult]) -> None:
    """The map with every route and, once there is a result, the step replay of one algorithm.

    A fragment: moving through the steps reruns only this function, not the whole page.
    """
    net = network()
    map_area = st.container()  # the map is above the controls but needs their value
    step = info = None
    if results:
        names = list(results)
        name = names[0]
        if len(names) > 1:
            name = st.radio("Replay", names, key="replay", horizontal=True)
        result = results[name]
        step_no = replay_controls(query, result)
        step = result.trace[step_no - 1]
        info = city_info(result, step_no, net.cities)
    figure = build_map(
        net,
        geometry(),
        border(),
        mode=query.mode,
        scenario=query.scenario,
        closed=query.closed,
        routes=results,
        start=query.start,
        goal=query.goal,
        step=step,
        city_info=info,
    )
    with map_area:
        route_map(figure)


# --- results ----------------------------------------------------------------------------------
def show_warnings(results: Mapping[str, SearchResult], cities: Mapping[str, City]) -> None:
    """Each message once: three algorithms can report the same missing route."""
    messages = [status_message(result, cities) for result in results.values()]
    for message in dict.fromkeys(m for m in messages if m):
        st.warning(message)


def show_explanation(points: list[str]) -> None:
    """The text box under the results. ``*`` is escaped, or two "A*" would turn into italics."""
    with st.container(border=True):
        st.markdown("**What this shows**")
        st.markdown("\n".join(f"- {point}" for point in points).replace("*", r"\*"))


def show_one(net: RoadNetwork, result: SearchResult) -> None:
    """Route, cards and road table of a single algorithm."""
    if result.found:
        st.markdown(f"**Route:** {route_text(result, net.cities)}")
    for column, (label, value) in zip(st.columns(5), metric_values(result).items(), strict=True):
        column.metric(label, value)
    if result.found:
        st.dataframe(hop_rows(result, net), hide_index=True)
    show_explanation(explain_one(result))


def show_all(net: RoadNetwork, results: Mapping[str, SearchResult]) -> None:
    """Comparison table, bar charts and explanation of all four algorithms."""
    table = style_table(comparison_rows(results, net.cities))
    # Streamlit ignores the style for missing values and would show "None".
    st.dataframe(table, hide_index=True, placeholder=NO_VALUE)
    st.plotly_chart(
        build_charts(results), theme=None, key="charts", config={"displayModeBar": False}
    )
    show_explanation(explain_all(results))


def show_results(net: RoadNetwork, query: Query, results: Mapping[str, SearchResult]) -> None:
    show_warnings(results, net.cities)
    if query.algorithm == ALL:
        show_all(net, results)
    else:
        show_one(net, results[query.algorithm])
    st.caption(query_caption(query.algorithm, query.mode, query.scenario, len(query.closed)))
    st.caption("Runtime includes recording the steps for the replay and changes from run to run.")


def main() -> None:
    st.set_page_config(page_title="Kosovo Route Finder", layout="wide")
    st.title("Kosovo Route Finder: GBFS, A*, RBFS, BFS")
    net = network()
    current, pressed = sidebar(net)
    if pressed:
        st.session_state["query"] = current
    query: Query | None = st.session_state.get("query")

    results: dict[str, SearchResult] = {}
    if query is not None:
        if query != current:
            st.info("Inputs changed: press Search to update the result.")
        with st.spinner("Searching…"):
            results = results_for(query)
    map_with_replay(query or current, results)
    if query is None:
        st.caption("Pick two cities and press **Search**.")
    else:
        show_results(net, query, results)
    st.caption(ATTRIBUTION)
    load_plotly()


main()
