"""Hand-written search algorithms (spec §6). No library search functions are used.

Every algorithm has the same signature::

    search(graph, start, goal, cost_fn, h_fn, *, record_trace=True) -> SearchResult
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Protocol

from kosovo_route_finder.algorithms import astar, bfs, gbfs, rbfs
from kosovo_route_finder.algorithms._common import CostFn, HeuristicFn
from kosovo_route_finder.graph import SearchGraph
from kosovo_route_finder.result import SearchResult


class SearchFn(Protocol):
    def __call__(
        self,
        graph: SearchGraph,
        start: str,
        goal: str,
        cost_fn: CostFn,
        h_fn: HeuristicFn,
        *,
        record_trace: bool = True,
    ) -> SearchResult: ...


#: Name -> search function, in the order the app and the report show them.
ALGORITHMS: Mapping[str, SearchFn] = MappingProxyType(
    {
        bfs.NAME: bfs.search,
        gbfs.NAME: gbfs.search,
        astar.NAME: astar.search,
        rbfs.NAME: rbfs.search,
    }
)
