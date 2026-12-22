"""Greedy best-first search, the project's main algorithm (R&N §3.5.1).

Priority queue on h(n) only; g(n) is ignored. Graph search: a city is generated at most once.
Goal test on expansion. Fast and memory-light in practice, but not optimal, and blind to
traffic: h(n) is the same in every scenario, so the route never changes with traffic.
"""

import heapq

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
    path_metrics,
    reconstruct_path,
)
from kosovo_route_finder.enums import Event, Status
from kosovo_route_finder.graph import SearchGraph
from kosovo_route_finder.result import SearchResult

NAME = "GBFS"


def search(
    graph: SearchGraph,
    start: str,
    goal: str,
    cost_fn: CostFn,
    h_fn: HeuristicFn,
    *,
    record_trace: bool = True,
) -> SearchResult:
    """Run GBFS. ``cost_fn`` is unused for the search itself (it only reports the path cost)."""
    del cost_fn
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

    parents: dict[str, str | None] = {start: None}
    frontier: list[tuple[float, str]] = [(h_fn(start), start)]  # heap ordered by (h, id)
    reached = {start}  # frontier + explored
    memory.observe(1)
    while frontier:
        h, node = heapq.heappop(frontier)
        if node == goal:
            path = reconstruct_path(parents, goal)
            if tracer.enabled:
                cost = path_metrics(graph, path)[0]
                tracer.add(
                    Event.GOAL,
                    goal,
                    _order(frontier),
                    counter.order,
                    goal_note(tracer.name(goal), cost),
                    h=h,
                )
            return finish(path, Status.FOUND)
        counter.expand(node)
        for child in graph.neighbors(node):
            if child not in reached:
                reached.add(child)
                parents[child] = node
                heapq.heappush(frontier, (h_fn(child), child))
        memory.observe(len(reached))
        if tracer.enabled:
            tracer.add(
                Event.EXPAND,
                node,
                _order(frontier),
                counter.order,
                expand_note(tracer.name(node), h=h),
                h=h,
            )
    return finish(None, Status.NO_PATH)


def _order(frontier: list[tuple[float, str]]) -> list[str]:
    """Frontier cities in priority order (h, then id)."""
    return [node for _, node in sorted(frontier)]
