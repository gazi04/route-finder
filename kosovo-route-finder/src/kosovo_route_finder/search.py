"""Facade: one call runs one search (or all of them) on the road network.

The app and the experiments script call only this module. It validates the input, builds the
search view for the mode, scenario and closures, builds the heuristic for the goal, and
dispatches through ``ALGORITHMS``. Cost in distance mode is km; in time mode it is minutes under
the scenario. In distance mode the reported minutes assume Normal traffic (D-018).
"""

from collections.abc import Iterable

from kosovo_route_finder.algorithms import ALGORITHMS
from kosovo_route_finder.algorithms._common import check_endpoints
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork, SearchGraph, make_view
from kosovo_route_finder.heuristics import Heuristic, make_heuristic
from kosovo_route_finder.result import SearchResult


def _check_algorithm(algorithm: str) -> None:
    if algorithm not in ALGORITHMS:
        known = ", ".join(ALGORITHMS)
        raise ValueError(f"unknown algorithm {algorithm!r} (known: {known})")


def _prepare(
    network: RoadNetwork,
    start: str,
    goal: str,
    mode: CostMode | str,
    scenario: Scenario | str,
    closed: Iterable[str],
) -> SearchGraph:
    """Validate the shared input and build the view. Bad values raise ``ValueError``."""
    for what, cid in (("start", start), ("goal", goal)):
        if cid not in network.cities:
            raise ValueError(f"unknown {what} city {cid!r}")
    return make_view(network, CostMode(mode), Scenario(scenario), closed)


def run_on_view(
    view: SearchGraph,
    algorithm: str,
    start: str,
    goal: str,
    h: Heuristic | None = None,
    *,
    record_trace: bool = True,
) -> SearchResult:
    """Run one algorithm on a view that is already built (``graph.make_view``).

    For many searches with the same mode, scenario and closures, such as the experiments: the
    view is built once, and ``h`` (``make_heuristic`` for this ``goal`` and the view's mode) once
    per goal. Without ``h`` it is built here. Unknown algorithm or city raises ``ValueError``.
    """
    _check_algorithm(algorithm)
    check_endpoints(view, start, goal)
    if h is None:
        h = make_heuristic(view.cities, goal, view.mode)
    return ALGORITHMS[algorithm](view, start, goal, view.cost, h, record_trace=record_trace)


def run_search(
    network: RoadNetwork,
    algorithm: str,
    start: str,
    goal: str,
    mode: CostMode | str,
    scenario: Scenario | str,
    closed: Iterable[str] = frozenset(),
    *,
    record_trace: bool = True,
) -> SearchResult:
    """Run one algorithm from ``start`` to ``goal``.

    ``algorithm`` is a key of ``ALGORITHMS`` (``"BFS"``, ``"GBFS"``, ``"A*"``, ``"RBFS"``).
    ``mode`` and ``scenario`` take the enum or its string value. ``closed`` holds road ids.
    Unknown algorithm, city, mode, scenario or road id raises ``ValueError``.
    Pass ``record_trace=False`` when timing.
    """
    _check_algorithm(algorithm)
    view = _prepare(network, start, goal, mode, scenario, closed)
    return run_on_view(view, algorithm, start, goal, record_trace=record_trace)


def run_all(
    network: RoadNetwork,
    start: str,
    goal: str,
    mode: CostMode | str,
    scenario: Scenario | str,
    closed: Iterable[str] = frozenset(),
    *,
    record_trace: bool = True,
) -> dict[str, SearchResult]:
    """Run every algorithm on the same view; keys follow the ``ALGORITHMS`` order."""
    view = _prepare(network, start, goal, mode, scenario, closed)
    h = make_heuristic(view.cities, goal, view.mode)
    return {
        name: run_on_view(view, name, start, goal, h, record_trace=record_trace)
        for name in ALGORITHMS
    }
