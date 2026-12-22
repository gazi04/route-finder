"""A* search, the optimal reference (R&N §3.5.2).

Priority queue on f = g + h (ties: h, then id), explored set, best-g map and lazy deletion:
when a cheaper route to a city is found, a new queue entry is pushed and the old one is skipped
when popped (a stale pop is not an expansion). Goal test on expansion. Optimal because h is
consistent (tested in ``test_heuristics``).
"""

import heapq
import math

from kosovo_route_finder.algorithms._common import (
    CostFn,
    ExpansionCounter,
    HeuristicFn,
    MemoryMeter,
    Stopwatch,
    Tracer,
    build_result,
    check_endpoints,
    expand_note,
    goal_note,
    reconstruct_path,
)
from kosovo_route_finder.enums import Event, Status
from kosovo_route_finder.graph import SearchGraph
from kosovo_route_finder.result import SearchResult

NAME = "A*"

Entry = tuple[float, float, str, float]  # (f, h, city, g)


def search(
    graph: SearchGraph,
    start: str,
    goal: str,
    cost_fn: CostFn,
    h_fn: HeuristicFn,
    *,
    record_trace: bool = True,
) -> SearchResult:
    """Run A*."""
    check_endpoints(graph, start, goal)
    clock = Stopwatch()
    counter = ExpansionCounter()
    memory = MemoryMeter()
    tracer = Tracer(graph, record=record_trace)

    def finish(path: list[str] | None, status: Status) -> SearchResult:
        runtime = clock.elapsed_ms()
        return build_result(
            algorithm=NAME,
            graph=graph,
            start=start,
            goal=goal,
            path=path,
            status=status,
            counter=counter,
            memory=memory,
            runtime_ms=runtime,
            tracer=tracer,
        )

    h0 = h_fn(start)
    frontier: list[Entry] = [(h0, h0, start, 0.0)]
    best_g: dict[str, float] = {start: 0.0}  # every city in frontier or explored
    parents: dict[str, str | None] = {start: None}
    explored: set[str] = set()
    memory.observe(1)
    while frontier:
        f, h, node, g = heapq.heappop(frontier)
        if node in explored or g > best_g[node]:
            continue  # stale entry (lazy deletion)
        if node == goal:
            path = reconstruct_path(parents, goal)
            if tracer.enabled:
                tracer.add(
                    Event.GOAL,
                    goal,
                    _order(frontier, explored, best_g),
                    counter.order,
                    goal_note(tracer.name(goal), g),
                    f=f,
                    g=g,
                    h=h,
                )
            return finish(path, Status.FOUND)
        explored.add(node)
        counter.expand(node)
        for child in graph.neighbors(node):
            if child in explored:
                continue  # consistent h: an explored city already has its optimal g
            child_g = g + cost_fn(node, child)
            if child_g < best_g.get(child, math.inf):
                best_g[child] = child_g
                parents[child] = node
                child_h = h_fn(child)
                heapq.heappush(frontier, (child_g + child_h, child_h, child, child_g))
        memory.observe(len(best_g))
        if tracer.enabled:
            tracer.add(
                Event.EXPAND,
                node,
                _order(frontier, explored, best_g),
                counter.order,
                expand_note(tracer.name(node), g=g, h=h, f=f),
                f=f,
                g=g,
                h=h,
            )
    return finish(None, Status.NO_PATH)


def _order(frontier: list[Entry], explored: set[str], best_g: dict[str, float]) -> list[str]:
    """Live frontier cities (stale entries dropped) in priority order (f, h, id)."""
    live = [e for e in frontier if e[2] not in explored and e[3] == best_g[e[2]]]
    return [e[2] for e in sorted(live)]
