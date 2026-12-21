"""Search output: ``SearchResult`` and its step-by-step ``TraceStep`` list (spec §6.1-§6.2)."""

import math
from dataclasses import dataclass
from typing import Any

from kosovo_route_finder.enums import CostMode, Event, Scenario, Status


@dataclass(frozen=True, slots=True)
class TraceStep:
    """One step of a search, for the step slider.

    ``frontier`` is ordered by the algorithm's priority (then id); ``explored`` lists every city
    expanded so far, in expansion order (RBFS: each city once, at its first expansion).
    """

    step: int
    event: Event
    current: str
    frontier: tuple[str, ...]
    explored: tuple[str, ...]
    note: str
    f: float | None = None
    g: float | None = None
    h: float | None = None


@dataclass(frozen=True, slots=True)
class SearchResult:
    """Everything one search run reports.

    When no path is found, ``path`` and ``path_roads`` are empty and the three path totals are
    ``math.inf``. ``runtime_ms`` covers the whole search call (trace recording included unless it
    was turned off).
    """

    algorithm: str
    start: str
    goal: str
    mode: CostMode
    scenario: Scenario
    status: Status
    path: tuple[str, ...]
    path_roads: tuple[str, ...]
    path_cost: float
    path_km: float
    path_minutes: float
    nodes_expanded: int
    unique_nodes_expanded: int
    max_memory: int
    runtime_ms: float
    trace: tuple[TraceStep, ...]
    trace_truncated: bool

    @property
    def found(self) -> bool:
        return self.status is Status.FOUND

    @property
    def re_expansions(self) -> int:
        """Expansions of a city that had already been expanded before (RBFS only, in practice)."""
        return self.nodes_expanded - self.unique_nodes_expanded

    @property
    def path_edges(self) -> int:
        """Number of roads on the path."""
        return max(len(self.path) - 1, 0)

    def to_row(self) -> dict[str, Any]:
        """Flat dict for one CSV / DataFrame row (the trace is left out)."""
        return {
            "algorithm": self.algorithm,
            "start": self.start,
            "goal": self.goal,
            "mode": self.mode.value,
            "scenario": self.scenario.value,
            "status": self.status.value,
            "found": self.found,
            "path": " > ".join(self.path),
            "path_roads": " > ".join(self.path_roads),
            "path_edges": self.path_edges,
            "path_cost": self.path_cost,
            "path_km": self.path_km,
            "path_minutes": self.path_minutes,
            "nodes_expanded": self.nodes_expanded,
            "unique_nodes_expanded": self.unique_nodes_expanded,
            "re_expansions": self.re_expansions,
            "max_memory": self.max_memory,
            "runtime_ms": self.runtime_ms,
            "trace_steps": len(self.trace),
            "trace_truncated": self.trace_truncated,
        }


NOT_FOUND_COST: float = math.inf
