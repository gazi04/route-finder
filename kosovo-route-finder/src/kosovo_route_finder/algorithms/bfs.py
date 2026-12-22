"""Breadth-first search: the uninformed baseline (R&N §3.4.1).

FIFO queue, graph search, goal test when a city is *generated*. It finds the route with the
fewest roads, ignoring km and minutes, which is why it is often longer than A*'s.
"""

from collections import deque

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

NAME = "BFS"


def search(
    graph: SearchGraph,
    start: str,
    goal: str,
    cost_fn: CostFn,
    h_fn: HeuristicFn,
    *,
    record_trace: bool = True,
) -> SearchResult:
    """Run BFS. ``cost_fn`` and ``h_fn`` are unused; they keep the common signature."""
    del cost_fn, h_fn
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
    memory.observe(1)
    if start == goal:
        tracer.add(Event.GOAL, goal, (), (), goal_note(tracer.name(goal), 0.0))
        return finish([start], Status.FOUND)

    frontier: deque[str] = deque([start])
    reached = {start}  # frontier + explored (+ goal once generated)
    while frontier:
        node = frontier.popleft()
        counter.expand(node)
        found = False
        for child in graph.neighbors(node):
            if child in reached:
                continue
            reached.add(child)
            parents[child] = node
            if child == goal:
                found = True
                break
            frontier.append(child)
        memory.observe(len(reached))
        if tracer.enabled:
            tracer.add(Event.EXPAND, node, frontier, counter.order, expand_note(tracer.name(node)))
        if found:
            path = reconstruct_path(parents, goal)
            if tracer.enabled:
                cost = path_metrics(graph, path)[0]
                tracer.add(
                    Event.GOAL, goal, frontier, counter.order, goal_note(tracer.name(goal), cost)
                )
            return finish(path, Status.FOUND)
    return finish(None, Status.NO_PATH)
