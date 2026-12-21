"""Road network: load and validate the data, then build per-search graph views.

``RoadNetwork`` is the immutable base (all cities and roads, parallel roads included).
``make_view`` turns it into a ``SearchGraph`` for one search: it applies closures, the cost mode
and the traffic scenario, and collapses parallel roads to the cheapest one (D-023). The
algorithms only ever see a ``SearchGraph``: a simple undirected graph, one edge per city pair.
"""

import json
import logging
import math
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from kosovo_route_finder.config import (
    DATA_DIR,
    DISTANCE_MODE_MINUTES_SCENARIO,
    MAX_ROADS_PER_PAIR,
    PLACEHOLDER_FACTOR,
)
from kosovo_route_finder.enums import CostMode, RoadSource, RoadType, Scenario, TrafficLevel
from kosovo_route_finder.geo import haversine_km
from kosovo_route_finder.traffic import edge_minutes

logger = logging.getLogger(__name__)

PairKey = frozenset[str]


@dataclass(frozen=True, slots=True)
class City:
    """A graph node."""

    id: str
    name: str
    lat: float
    lon: float


@dataclass(frozen=True, slots=True)
class Road:
    """An undirected inter-city road. Several roads may join the same pair of cities."""

    id: str
    a: str
    b: str
    km: float
    type: RoadType
    base_traffic: TrafficLevel
    ref: str | None
    source: RoadSource

    @property
    def endpoints(self) -> tuple[str, str]:
        return (self.a, self.b)

    @property
    def pair(self) -> PairKey:
        return frozenset((self.a, self.b))

    @property
    def km_is_placeholder(self) -> bool:
        return self.source is RoadSource.PLACEHOLDER


@dataclass(frozen=True, slots=True)
class RoadNetwork:
    """All cities and roads, validated. Never mutated."""

    cities: Mapping[str, City]
    roads: Mapping[str, Road]
    roads_by_pair: Mapping[PairKey, tuple[Road, ...]]

    def straight_km(self, u: str, v: str) -> float:
        """Straight-line distance between two cities."""
        a, b = self.cities[u], self.cities[v]
        return haversine_km(a.lat, a.lon, b.lat, b.lon)

    def is_connected(self) -> bool:
        """True if every city can reach every other city using all roads."""
        adjacency: dict[str, set[str]] = {cid: set() for cid in self.cities}
        for road in self.roads.values():
            adjacency[road.a].add(road.b)
            adjacency[road.b].add(road.a)
        return _reachable(adjacency, next(iter(sorted(self.cities)))) == set(self.cities)


@dataclass(frozen=True, slots=True)
class Edge:
    """The road chosen between two neighbouring cities for one search."""

    road_id: str
    km: float
    minutes: float
    cost: float


@dataclass(frozen=True, slots=True)
class SearchGraph:
    """One search's simple graph: closures, mode and scenario applied; one edge per city pair."""

    mode: CostMode
    scenario: Scenario
    closed: frozenset[str]
    cities: Mapping[str, City]
    _adjacency: Mapping[str, tuple[str, ...]]
    _edges: Mapping[tuple[str, str], Edge]

    @property
    def nodes(self) -> tuple[str, ...]:
        """All city ids, sorted."""
        return tuple(sorted(self.cities))

    def neighbors(self, u: str) -> tuple[str, ...]:
        """Cities directly reachable from ``u`` over an open road, sorted by id."""
        return self._adjacency[u]

    def has_edge(self, u: str, v: str) -> bool:
        return (u, v) in self._edges

    def edge(self, u: str, v: str) -> Edge:
        return self._edges[(u, v)]

    def cost(self, u: str, v: str) -> float:
        """Edge cost in the active mode (km or minutes)."""
        return self._edges[(u, v)].cost

    def km(self, u: str, v: str) -> float:
        return self._edges[(u, v)].km

    def minutes(self, u: str, v: str) -> float:
        return self._edges[(u, v)].minutes

    def road_between(self, u: str, v: str) -> str:
        """Id of the road chosen between ``u`` and ``v``."""
        return self._edges[(u, v)].road_id

    def reachable_from(self, start: str) -> set[str]:
        """All cities reachable from ``start`` (used by tests and the UI, not the algorithms)."""
        return _reachable(self._adjacency, start)


def _reachable(adjacency: Mapping[str, Iterable[str]], start: str) -> set[str]:
    seen = {start}
    queue = deque([start])
    while queue:
        for nxt in adjacency[queue.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def _enum(enum_type: type[Any], value: Any, what: str) -> Any:
    try:
        return enum_type(value)
    except ValueError:
        allowed = ", ".join(e.value for e in enum_type)
        raise ValueError(f"{what}: invalid value {value!r} (allowed: {allowed})") from None


def placeholder_km(straight_km: float) -> float:
    """Placeholder road length: straight line x factor, rounded *up* to 0.1 km."""
    return math.ceil(straight_km * PLACEHOLDER_FACTOR * 10) / 10


def build_network(
    cities: Iterable[Mapping[str, Any]], roads: Iterable[Mapping[str, Any]]
) -> RoadNetwork:
    """Validate raw city and road records and build the network.

    Raises ``ValueError`` on: duplicate city id, unknown city, self loop, duplicate road id,
    more than ``MAX_ROADS_PER_PAIR`` roads per pair, invalid enum, non-positive km, or
    ``km`` shorter than the straight-line distance (that would break heuristic admissibility).
    Missing ``km`` is filled with ``placeholder_km`` and the road's source becomes placeholder.
    """
    city_map: dict[str, City] = {}
    for raw in cities:
        cid = str(raw["id"])
        if cid in city_map:
            raise ValueError(f"duplicate city id {cid!r}")
        city_map[cid] = City(cid, str(raw["name"]), float(raw["lat"]), float(raw["lon"]))

    road_map: dict[str, Road] = {}
    by_pair: dict[PairKey, list[Road]] = {}
    placeholders: list[str] = []
    for raw in roads:
        rid = str(raw["id"])
        what = f"road {rid!r}"
        a, b = str(raw["from"]), str(raw["to"])
        if rid in road_map:
            raise ValueError(f"duplicate road id {rid!r}")
        for end in (a, b):
            if end not in city_map:
                raise ValueError(f"{what}: unknown city {end!r}")
        if a == b:
            raise ValueError(f"{what}: self loop on {a!r}")

        ca, cb = city_map[a], city_map[b]
        straight = haversine_km(ca.lat, ca.lon, cb.lat, cb.lon)
        source = _enum(RoadSource, raw.get("source", RoadSource.MANUAL), what)
        km_raw = raw.get("km")
        if km_raw is None:
            km = placeholder_km(straight)
            source = RoadSource.PLACEHOLDER
            placeholders.append(rid)
        else:
            km = float(km_raw)
            if km <= 0:
                raise ValueError(f"{what}: km must be positive, got {km}")
            if km < straight:
                raise ValueError(
                    f"{what}: km {km} is shorter than the straight-line distance "
                    f"{straight:.2f} km; the heuristic would no longer be admissible"
                )

        road = Road(
            id=rid,
            a=a,
            b=b,
            km=km,
            type=_enum(RoadType, raw["type"], what),
            base_traffic=_enum(TrafficLevel, raw["base_traffic"], what),
            ref=raw.get("ref"),
            source=source,
        )
        siblings = by_pair.setdefault(road.pair, [])
        if len(siblings) >= MAX_ROADS_PER_PAIR:
            raise ValueError(f"{what}: more than {MAX_ROADS_PER_PAIR} roads between {a} and {b}")
        siblings.append(road)
        road_map[rid] = road

    if placeholders:
        logger.warning(
            "%d of %d roads have no km; using placeholder straight-line x %.2f (%s)",
            len(placeholders),
            len(road_map),
            PLACEHOLDER_FACTOR,
            ", ".join(placeholders),
        )

    return RoadNetwork(
        cities=MappingProxyType(city_map),
        roads=MappingProxyType(road_map),
        roads_by_pair=MappingProxyType(
            {pair: tuple(sorted(rs, key=lambda r: r.id)) for pair, rs in by_pair.items()}
        ),
    )


def load_network(data_dir: Path | None = None) -> RoadNetwork:
    """Read ``cities.json`` and ``roads.json`` from ``data_dir`` and build the network."""
    directory = DATA_DIR if data_dir is None else data_dir
    cities = json.loads((directory / "cities.json").read_text(encoding="utf-8"))
    roads = json.loads((directory / "roads.json").read_text(encoding="utf-8"))
    return build_network(cities, roads)


def make_view(
    network: RoadNetwork,
    mode: CostMode,
    scenario: Scenario,
    closed: Iterable[str] = (),
) -> SearchGraph:
    """Build the simple graph one search runs on; ``network`` itself is never changed.

    Closed roads are dropped. Of the remaining parallel roads between two cities, the one with
    the lowest cost in ``mode`` wins (ties broken by road id). ``scenario`` sets travel times in
    time mode; in distance mode minutes are reported under ``DISTANCE_MODE_MINUTES_SCENARIO``.
    """
    closed_set = frozenset(closed)
    unknown = sorted(closed_set - network.roads.keys())
    if unknown:
        raise ValueError(f"unknown road id(s) to close: {', '.join(unknown)}")

    minutes_scenario = scenario if mode is CostMode.TIME else DISTANCE_MODE_MINUTES_SCENARIO
    neighbours: dict[str, list[str]] = {cid: [] for cid in network.cities}
    edges: dict[tuple[str, str], Edge] = {}
    for roads in network.roads_by_pair.values():
        candidates: list[Edge] = []
        for road in roads:
            if road.id in closed_set:
                continue
            minutes = edge_minutes(
                road.km, road.type, road.base_traffic, road.endpoints, minutes_scenario
            )
            cost = road.km if mode is CostMode.DISTANCE else minutes
            candidates.append(Edge(road.id, road.km, minutes, cost))
        if not candidates:
            continue
        best = min(candidates, key=lambda e: (e.cost, e.road_id))
        a, b = roads[0].a, roads[0].b
        edges[(a, b)] = edges[(b, a)] = best
        neighbours[a].append(b)
        neighbours[b].append(a)

    return SearchGraph(
        mode=mode,
        scenario=scenario,
        closed=closed_set,
        cities=network.cities,
        _adjacency=MappingProxyType({c: tuple(sorted(ns)) for c, ns in neighbours.items()}),
        _edges=MappingProxyType(edges),
    )
