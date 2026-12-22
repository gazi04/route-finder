"""Shared building blocks for the four algorithms: counting, memory, tracing, timing, results.

Each algorithm keeps its own search logic and uses these helpers so that every metric is
measured the same way:

* ``ExpansionCounter``: an expansion is each time a city's successors are generated.
* ``MemoryMeter``: peak number of city records held at once (definition per algorithm, D-019).
* ``Tracer``: records ``TraceStep``s; a no-op when tracing is off, and capped at ``max_steps``.
* ``Stopwatch``: wall-clock time with ``time.perf_counter``.
* ``build_result``: turns a found path (or none) into a ``SearchResult``.
"""

import itertools
import math
import time
from collections.abc import Callable, Iterable, Mapping, Sequence

from kosovo_route_finder.config import MAX_TRACE_STEPS
from kosovo_route_finder.enums import Event, Status
from kosovo_route_finder.graph import SearchGraph
from kosovo_route_finder.result import NOT_FOUND_COST, SearchResult, TraceStep

CostFn = Callable[[str, str], float]
HeuristicFn = Callable[[str], float]


def check_endpoints(graph: SearchGraph, start: str, goal: str) -> None:
    """Raise ``ValueError`` if ``start`` or ``goal`` is not a city of ``graph``."""
    for what, cid in (("start", start), ("goal", goal)):
        if cid not in graph.cities:
            raise ValueError(f"unknown {what} city {cid!r}")


class ExpansionCounter:
    """Counts expansions, repeats included, and remembers first-expansion order."""

    __slots__ = ("_order", "_seen", "total")

    def __init__(self) -> None:
        self.total = 0
        self._seen: set[str] = set()
        self._order: list[str] = []

    def expand(self, node: str) -> bool:
        """Count one expansion of ``node``; return True if it is the first one."""
        self.total += 1
        if node in self._seen:
            return False
        self._seen.add(node)
        self._order.append(node)
        return True

    @property
    def unique(self) -> int:
        return len(self._seen)

    @property
    def order(self) -> tuple[str, ...]:
        """Distinct expanded cities, in order of first expansion."""
        return tuple(self._order)


class MemoryMeter:
    """Tracks the peak of a size the algorithm reports after each change."""

    __slots__ = ("peak",)

    def __init__(self) -> None:
        self.peak = 0

    def observe(self, size: int) -> None:
        if size > self.peak:
            self.peak = size


class Tracer:
    """Collects trace steps, at most ``max_steps`` of them.

    Algorithms check ``enabled`` before building frontier lists, so a disabled tracer costs
    almost nothing. ``enabled`` stays True until a step is offered past the cap: that step is
    dropped, the trace is marked truncated, and from then on ``enabled`` is False.
    """

    __slots__ = ("_names", "_record", "max_steps", "steps", "truncated")

    def __init__(
        self, graph: SearchGraph, *, record: bool = True, max_steps: int = MAX_TRACE_STEPS
    ) -> None:
        self._names = {cid: city.name for cid, city in graph.cities.items()}
        self._record = record
        self.max_steps = max_steps
        self.steps: list[TraceStep] = []
        self.truncated = False

    @property
    def enabled(self) -> bool:
        return self._record and not self.truncated

    def name(self, cid: str) -> str:
        """Display name of a city, for notes."""
        return self._names[cid]

    def add(
        self,
        event: Event,
        current: str,
        frontier: Iterable[str],
        explored: Iterable[str],
        note: str,
        *,
        f: float | None = None,
        g: float | None = None,
        h: float | None = None,
    ) -> None:
        if not self._record:
            return
        if len(self.steps) >= self.max_steps:
            self.truncated = True
            return
        self.steps.append(
            TraceStep(
                step=len(self.steps) + 1,
                event=event,
                current=current,
                frontier=tuple(frontier),
                explored=tuple(explored),
                note=note,
                f=f,
                g=g,
                h=h,
            )
        )


class Stopwatch:
    """Starts on creation; ``elapsed_ms()`` reads the time since then."""

    __slots__ = ("_t0",)

    def __init__(self) -> None:
        self._t0 = time.perf_counter()

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self._t0) * 1000.0


# --- notes ---------------------------------------------------------------------


def _fmt(value: float) -> str:
    return "∞" if math.isinf(value) else f"{value:.1f}"


def values_text(*, g: float | None = None, h: float | None = None, f: float | None = None) -> str:
    """``"g=12.0, h=32.4, f=44.4"`` with only the values given."""
    parts = [f"{k}={_fmt(v)}" for k, v in (("g", g), ("h", h), ("f", f)) if v is not None]
    return ", ".join(parts)


def expand_note(
    name: str, *, g: float | None = None, h: float | None = None, f: float | None = None
) -> str:
    """``"Expand Ferizaj (h=32.4)"``."""
    values = values_text(g=g, h=h, f=f)
    return f"Expand {name}" + (f" ({values})" if values else "")


def goal_note(name: str, cost: float) -> str:
    """``"Goal reached: Prizren (cost 61.3)"``."""
    return f"Goal reached: {name} (cost {_fmt(cost)})"


def backtrack_note(name: str, best_f: float, f_limit: float) -> str:
    """``"Backtrack from Ferizaj: best f=51.2 > f_limit=48.0"`` (RBFS)."""
    return f"Backtrack from {name}: best f={_fmt(best_f)} > f_limit={_fmt(f_limit)}"


# --- paths and results -------------------------------------------------------------


def reconstruct_path(parents: Mapping[str, str | None], goal: str) -> list[str]:
    """Follow parent links from ``goal`` back to the start (whose parent is ``None``)."""
    path = [goal]
    parent = parents[goal]
    while parent is not None:
        path.append(parent)
        parent = parents[parent]
    path.reverse()
    return path


def path_metrics(graph: SearchGraph, path: Sequence[str]) -> tuple[float, float, float, list[str]]:
    """``(cost, km, minutes, road_ids)`` of a path, summed edge by edge from the graph."""
    cost = km = minutes = 0.0
    roads: list[str] = []
    for u, v in itertools.pairwise(path):
        edge = graph.edge(u, v)
        cost += edge.cost
        km += edge.km
        minutes += edge.minutes
        roads.append(edge.road_id)
    return cost, km, minutes, roads


def build_result(
    *,
    algorithm: str,
    graph: SearchGraph,
    start: str,
    goal: str,
    path: Sequence[str] | None,
    status: Status,
    counter: ExpansionCounter,
    memory: MemoryMeter,
    runtime_ms: float,
    tracer: Tracer,
) -> SearchResult:
    """Assemble a ``SearchResult``. ``path`` must be given exactly when ``status`` is FOUND."""
    if (path is not None) != (status is Status.FOUND):
        raise ValueError(f"path/status mismatch: status={status}, path={path!r}")
    if path is not None:
        cost, km, minutes, roads = path_metrics(graph, path)
        path_t, roads_t = tuple(path), tuple(roads)
    else:
        cost = km = minutes = NOT_FOUND_COST
        path_t, roads_t = (), ()
    return SearchResult(
        algorithm=algorithm,
        start=start,
        goal=goal,
        mode=graph.mode,
        scenario=graph.scenario,
        status=status,
        path=path_t,
        path_roads=roads_t,
        path_cost=cost,
        path_km=km,
        path_minutes=minutes,
        nodes_expanded=counter.total,
        unique_nodes_expanded=counter.unique,
        max_memory=memory.peak,
        runtime_ms=runtime_ms,
        trace=tuple(tracer.steps),
        trace_truncated=tracer.truncated,
    )
