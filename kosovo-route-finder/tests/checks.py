"""Shared checks every search result must pass, whatever the algorithm."""

import itertools
import math

import pytest

from kosovo_route_finder.algorithms import ALGORITHMS
from kosovo_route_finder.enums import CostMode, Event
from kosovo_route_finder.graph import SearchGraph
from kosovo_route_finder.heuristics import make_heuristic
from kosovo_route_finder.result import SearchResult


def run(
    algorithm: str, view: SearchGraph, start: str, goal: str, *, record_trace: bool = True
) -> SearchResult:
    """Run ``algorithm`` the way the facade will: cost from the view, h for the goal."""
    h = make_heuristic(view.cities, goal, view.mode)
    return ALGORITHMS[algorithm](view, start, goal, view.cost, h, record_trace=record_trace)


def assert_valid_result(view: SearchGraph, r: SearchResult) -> None:
    """Invariants from docs/IMPLEMENTATION.md (result model)."""
    assert r.re_expansions == r.nodes_expanded - r.unique_nodes_expanded
    assert r.re_expansions >= 0
    assert r.max_memory >= 1
    assert r.runtime_ms >= 0
    if not r.found:
        assert r.path == ()
        assert math.isinf(r.path_cost)
        return
    assert r.path[0] == r.start
    assert r.path[-1] == r.goal
    assert len(set(r.path)) == len(r.path), "path repeats a city"
    edges = list(itertools.pairwise(r.path))
    for u, v in edges:
        assert view.has_edge(u, v), (u, v)
    assert len(r.path_roads) == r.path_edges
    assert r.path_roads == tuple(view.road_between(u, v) for u, v in edges)
    km = sum(view.km(u, v) for u, v in edges)
    minutes = sum(view.minutes(u, v) for u, v in edges)
    assert r.path_km == pytest.approx(km)
    assert r.path_minutes == pytest.approx(minutes)
    assert r.path_cost == pytest.approx(km if view.mode is CostMode.DISTANCE else minutes)


def assert_valid_trace(r: SearchResult) -> None:
    """Trace invariants (only meaningful when the trace was recorded and not truncated)."""
    assert not r.trace_truncated
    assert [s.step for s in r.trace] == list(range(1, len(r.trace) + 1))
    expands = [s for s in r.trace if s.event is Event.EXPAND]
    assert len(expands) == r.nodes_expanded
    if r.found:
        assert r.trace[-1].event is Event.GOAL
        assert r.trace[-1].current == r.goal
    for s in r.trace:
        assert len(set(s.explored)) == len(s.explored)
