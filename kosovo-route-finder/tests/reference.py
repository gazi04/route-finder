"""Test oracle: plain Dijkstra and hop-count BFS, plus shared test cases.

Deliberately simple and independent of the algorithms under test. Never imported by the package.
"""

import heapq
import math
from collections import deque

from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import SearchGraph

#: The 4 cost configurations: distance (scenario only affects reported minutes) + 3 time modes.
ALL_CONFIGS: list[tuple[CostMode, Scenario]] = [
    (CostMode.DISTANCE, Scenario.NORMAL),
    (CostMode.TIME, Scenario.NO_TRAFFIC),
    (CostMode.TIME, Scenario.NORMAL),
    (CostMode.TIME, Scenario.RUSH_HOUR),
]

CONFIG_IDS = [f"{mode}-{scenario}" for mode, scenario in ALL_CONFIGS]


def dijkstra(graph: SearchGraph, source: str) -> dict[str, float]:
    """Optimal cost from ``source`` to every city; unreachable cities get ``math.inf``."""
    dist = dict.fromkeys(graph.nodes, math.inf)
    dist[source] = 0.0
    heap = [(0.0, source)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v in graph.neighbors(u):
            nd = d + graph.cost(u, v)
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(heap, (nd, v))
    return dist


def hop_counts(graph: SearchGraph, source: str) -> dict[str, float]:
    """Fewest roads from ``source`` to every city; unreachable cities get ``math.inf``."""
    hops = dict.fromkeys(graph.nodes, math.inf)
    hops[source] = 0
    queue = deque([source])
    while queue:
        u = queue.popleft()
        for v in graph.neighbors(u):
            if hops[v] == math.inf:
                hops[v] = hops[u] + 1
                queue.append(v)
    return hops
