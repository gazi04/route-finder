"""Recursive best-first search (R&N 3rd ed., §3.5.3, Fig. 3.26).

Optimal like A* (with an admissible h) but with memory linear in the depth of the search: it keeps
only the current path and the successor lists along it. The price is re-expansion: when the best
child's f exceeds ``f_limit`` (the f of the best alternative elsewhere), RBFS backtracks, stores the
child's backed-up f, and may later expand the same cities again.

Pseudocode (R&N Fig. 3.26), as implemented below::

    RBFS(node, f_limit):
        if GOAL-TEST(node): return SOLUTION(node), node.f
        successors = children of node             (not on the current path: cycle check)
        if successors is empty: return failure, inf
        for s in successors: s.f = max(s.g + s.h, node.f)
        loop:
            best = lowest-f successor
            if best.f > f_limit: return failure, best.f
            alternative = second-lowest f
            result, best.f = RBFS(best, min(f_limit, alternative))
            if result != failure: return result, best.f

Fixes beyond the pseudocode (docs/IMPLEMENTATION.md, D-019):

* ``best.f == inf`` returns failure. Without it, the root call (``f_limit = inf``) loops forever
  when no path exists, because ``inf > inf`` is false.
* A cap of ``RBFS_MAX_EXPANSIONS``: with no path, RBFS explores every simple path, which grows
  exponentially. Reaching the cap returns ``status = limit``.
* Memory = peak of ``1 (root) + sum of successor-list lengths`` over the recursion stack, so each
  stored city record counts once.
"""

import math
import sys
from dataclasses import dataclass

from kosovo_route_finder.algorithms._common import (
    CostFn,
    ExpansionCounter,
    HeuristicFn,
    MemoryMeter,
    Stopwatch,
    Tracer,
    backtrack_note,
    build_result,
    check_endpoints,
    expand_note,
    goal_note,
)
from kosovo_route_finder.config import RBFS_MAX_EXPANSIONS
from kosovo_route_finder.enums import Event, Status
from kosovo_route_finder.graph import SearchGraph
from kosovo_route_finder.result import SearchResult

NAME = "RBFS"


@dataclass(slots=True)
class _Node:
    """A search-tree node; ``f`` is the backed-up f-value and changes during the search."""

    city: str
    g: float
    h: float
    f: float


class _LimitReachedError(Exception):
    """Raised inside the recursion when the expansion cap is hit."""


def search(
    graph: SearchGraph,
    start: str,
    goal: str,
    cost_fn: CostFn,
    h_fn: HeuristicFn,
    *,
    record_trace: bool = True,
    max_expansions: int = RBFS_MAX_EXPANSIONS,
) -> SearchResult:
    """Run RBFS. ``max_expansions`` overrides the safety cap (used by tests)."""
    check_endpoints(graph, start, goal)
    if len(graph.cities) + 100 > sys.getrecursionlimit():
        raise RuntimeError("graph too large for RBFS under the current recursion limit")
    clock = Stopwatch()
    counter = ExpansionCounter()
    memory = MemoryMeter()
    tracer = Tracer(graph, record=record_trace)

    path: list[str] = []  # cities on the current recursion path
    on_path: set[str] = set()
    frames: list[list[_Node]] = []  # successor list of every call on the stack
    stored = 1  # node records held: the root + every successor list on the stack

    def frontier() -> list[str]:
        """Stored alternatives (successors not on the current path), by (f, id), deduplicated."""
        waiting = sorted((n.f, n.city) for frame in frames for n in frame if n.city not in on_path)
        return list(dict.fromkeys(city for _, city in waiting))

    def rbfs(node: _Node, f_limit: float) -> tuple[list[str] | None, float]:
        nonlocal stored
        path.append(node.city)
        on_path.add(node.city)
        try:
            if node.city == goal:
                if tracer.enabled:
                    tracer.add(
                        Event.GOAL,
                        node.city,
                        frontier(),
                        counter.order,
                        goal_note(tracer.name(node.city), node.g),
                        f=node.f,
                        g=node.g,
                        h=node.h,
                    )
                return list(path), node.f

            if counter.total >= max_expansions:
                raise _LimitReachedError
            counter.expand(node.city)
            successors: list[_Node] = []
            for child in graph.neighbors(node.city):
                if child in on_path:
                    continue  # cycle check: never revisit a city on the current path
                g = node.g + cost_fn(node.city, child)
                h = h_fn(child)
                successors.append(_Node(child, g, h, max(g + h, node.f)))
            frames.append(successors)
            stored += len(successors)
            memory.observe(stored)
            if tracer.enabled:
                tracer.add(
                    Event.EXPAND,
                    node.city,
                    frontier(),
                    counter.order,
                    expand_note(tracer.name(node.city), g=node.g, h=node.h, f=node.f),
                    f=node.f,
                    g=node.g,
                    h=node.h,
                )
            try:
                if not successors:
                    _trace_backtrack(node, math.inf, f_limit)
                    return None, math.inf
                while True:
                    successors.sort(key=lambda n: (n.f, n.city))
                    best = successors[0]
                    if best.f > f_limit or math.isinf(best.f):
                        _trace_backtrack(node, best.f, f_limit)
                        return None, best.f
                    alternative = successors[1].f if len(successors) > 1 else math.inf
                    result, best.f = rbfs(best, min(f_limit, alternative))
                    if result is not None:
                        return result, best.f
            finally:
                frames.pop()
                stored -= len(successors)
        finally:
            path.pop()
            on_path.discard(node.city)

    def _trace_backtrack(node: _Node, best_f: float, f_limit: float) -> None:
        if tracer.enabled:
            tracer.add(
                Event.BACKTRACK,
                node.city,
                frontier(),
                counter.order,
                backtrack_note(tracer.name(node.city), best_f, f_limit),
                f=best_f,
                g=node.g,
                h=node.h,
            )

    memory.observe(stored)
    h0 = h_fn(start)
    try:
        solution, _ = rbfs(_Node(start, 0.0, h0, h0), math.inf)
        status = Status.FOUND if solution is not None else Status.NO_PATH
    except _LimitReachedError:
        solution, status = None, Status.LIMIT

    runtime = clock.elapsed_ms()
    return build_result(
        algorithm=NAME,
        graph=graph,
        start=start,
        goal=goal,
        path=solution,
        status=status,
        counter=counter,
        memory=memory,
        runtime_ms=runtime,
        tracer=tracer,
    )
