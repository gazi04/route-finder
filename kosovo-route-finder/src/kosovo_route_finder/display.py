"""Text for the UI: labels, route text, result rows and messages (Phase 4).

Pure functions with no Streamlit import, so they are unit-tested directly and ``app.py`` stays
thin. All text is English (D-006); city names keep their diacritics.
"""

import itertools
import unicodedata
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from kosovo_route_finder.algorithms._common import values_text
from kosovo_route_finder.config import DISTANCE_MODE_MINUTES_SCENARIO, RBFS_MAX_EXPANSIONS
from kosovo_route_finder.enums import CostMode, Scenario, Status
from kosovo_route_finder.graph import City, Road, RoadNetwork
from kosovo_route_finder.heuristics import make_heuristic
from kosovo_route_finder.result import SearchResult, TraceStep
from kosovo_route_finder.traffic import edge_minutes

#: Radio labels for the cost mode and the traffic scenario.
MODE_LABELS: Mapping[CostMode, str] = MappingProxyType(
    {CostMode.DISTANCE: "Distance (km)", CostMode.TIME: "Travel time (min)"}
)
SCENARIO_LABELS: Mapping[Scenario, str] = MappingProxyType(
    {Scenario.NO_TRAFFIC: "No traffic", Scenario.NORMAL: "Normal", Scenario.RUSH_HOUR: "Rush hour"}
)

#: Algorithm choices in the UI: GBFS first, as the project's main algorithm.
ALGORITHM_ORDER: tuple[str, ...] = ("GBFS", "A*", "RBFS", "BFS")

#: UI choice that runs every algorithm; never a key of ``ALGORITHMS``.
ALL = "All"
ALGORITHM_CHOICES: tuple[str, ...] = (*ALGORITHM_ORDER, ALL)

NO_VALUE = "–"


def fold(text: str) -> str:
    """Sort key that ignores diacritics and case: ``"Çakor"`` -> ``"cakor"``."""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def city_order(cities: Mapping[str, City]) -> list[str]:
    """City ids sorted by display name, diacritics ignored (so "Ç…" sorts with "C")."""
    return sorted(cities, key=lambda cid: (fold(cities[cid].name), cid))


def road_label(road: Road, cities: Mapping[str, City]) -> str:
    """``"Ferizaj – Kaçanik (N2, 19.5 km)"``; names the road too, since a pair can have two."""
    details = f"{road.ref}, {road.km:.1f} km" if road.ref else f"{road.km:.1f} km"
    return f"{cities[road.a].name} – {cities[road.b].name} ({details})"


def closure_options(network: RoadNetwork) -> list[str]:
    """Road ids for the "Close roads" list, sorted by their label."""
    labels = {rid: road_label(road, network.cities) for rid, road in network.roads.items()}
    return sorted(labels, key=lambda rid: (fold(labels[rid]), rid))


def route_text(result: SearchResult, cities: Mapping[str, City]) -> str:
    """``"Prishtinë → Suharekë → Prizren"``; empty when no route was found."""
    return " → ".join(cities[cid].name for cid in result.path)


def _minutes_scenario(result: SearchResult) -> Scenario:
    """Distance mode reports minutes under Normal traffic (D-018)."""
    return result.scenario if result.mode is CostMode.TIME else DISTANCE_MODE_MINUTES_SCENARIO


def hop_rows(result: SearchResult, network: RoadNetwork) -> list[dict[str, Any]]:
    """One row per road on the route, for the small table under the result."""
    scenario = _minutes_scenario(result)
    rows = []
    for (u, v), road_id in zip(itertools.pairwise(result.path), result.path_roads, strict=True):
        road = network.roads[road_id]
        minutes = edge_minutes(road.km, road.type, road.base_traffic, road.endpoints, scenario)
        rows.append(
            {
                "From": network.cities[u].name,
                "To": network.cities[v].name,
                "Road": road.ref or NO_VALUE,
                "Type": road.type.value,
                "km": round(road.km, 1),
                "Minutes": round(minutes, 1),
            }
        )
    return rows


def minutes_label(mode: CostMode) -> str:
    """In distance mode the minutes always assume Normal traffic (D-018), so the label says so."""
    return "Travel time" if mode is CostMode.TIME else "Travel time (normal traffic)"


def metric_values(result: SearchResult) -> dict[str, str]:
    """The five result cards, label -> value, in display order."""
    found = result.found
    expanded = f"{result.nodes_expanded:,}"
    if result.re_expansions:
        expanded += f" ({result.re_expansions:,} re-expanded)"
    return {
        "Distance": f"{result.path_km:.1f} km" if found else NO_VALUE,
        minutes_label(result.mode): f"{result.path_minutes:.1f} min" if found else NO_VALUE,
        "Cities expanded": expanded,
        "Max memory": f"{result.max_memory:,}",
        "Runtime": f"{result.runtime_ms:.2f} ms",
    }


def status_message(result: SearchResult, cities: Mapping[str, City]) -> str | None:
    """Warning text when no route was found; ``None`` when it was."""
    if result.status is Status.FOUND:
        return None
    if result.status is Status.NO_PATH:
        a, b = cities[result.start].name, cities[result.goal].name
        return f"No route between {a} and {b} with the closed roads."
    return (
        f"{result.algorithm} stopped at its limit of {RBFS_MAX_EXPANSIONS:,} expansions without "
        "a route. RBFS can't prove that no route exists; A* or BFS can."
    )


def query_caption(algorithm: str, mode: CostMode, scenario: Scenario, n_closed: int) -> str:
    """``"GBFS · Distance (km) · Normal · 1 road closed"``: what the shown result is for."""
    traffic = SCENARIO_LABELS[scenario] if mode is CostMode.TIME else "Normal traffic minutes"
    closed = "no roads closed" if n_closed == 0 else f"{n_closed} road{'s' * (n_closed > 1)} closed"
    return " · ".join([algorithm, MODE_LABELS[mode], traffic, closed])


# --- step replay (Phase 5) ----------------------------------------------------------------------
def step_text(result: SearchResult, step_no: int) -> str:
    """``"Step 3 of 21: Expand Ferizaj (h=32.4)"``; ``step_no`` counts from 1."""
    return f"Step {step_no:,} of {len(result.trace):,}: {result.trace[step_no - 1].note}"


def _city_state(cid: str, step: TraceStep, places: Mapping[str, int], *, ranked: bool) -> str:
    """Where a city stands at ``step``; ``ranked`` adds its place in the frontier."""
    if cid == step.current:
        return "Current"
    explored = cid in step.explored
    if cid not in places:
        return "Explored" if explored else "Not reached yet"
    frontier = f"Frontier, place {places[cid]} of {len(places)}" if ranked else "Frontier"
    return f"Explored, {frontier[0].lower()}{frontier[1:]}" if explored else frontier


def city_info(result: SearchResult, step_no: int, cities: Mapping[str, City]) -> dict[str, str]:
    """Hover text of every city at one step: name, state, and the g/h/f known so far.

    A trace step holds values only for its current city, so each city shows those of the latest
    step it was current in (after an RBFS backtrack, f is the backed-up value). The others show
    only their h. BFS uses no values, so it shows none.
    """
    step = result.trace[step_no - 1]
    places = {cid: place for place, cid in enumerate(step.frontier, start=1)}
    # RBFS lists its stored alternatives by f, but may go on with a child further down the list.
    ranked = result.algorithm != "RBFS"

    values: dict[str, str] = {}
    if step.h is not None:
        h = make_heuristic(cities, result.goal, result.mode)
        values = {cid: values_text(h=h(cid)) for cid in cities}
        latest = {s.current: s for s in result.trace[:step_no]}
        values |= {cid: values_text(g=s.g, h=s.h, f=s.f) for cid, s in latest.items()}

    info = {}
    for cid, city in cities.items():
        lines = [city.name, _city_state(cid, step, places, ranked=ranked)]
        if cid in values:
            lines.append(values[cid])
        info[cid] = "<br>".join(lines)
    return info
