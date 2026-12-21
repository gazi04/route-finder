"""Heuristics h(n) for both cost modes (spec §5.4).

Both are admissible *and* consistent:

* distance: ``h(n) = haversine(n, goal)``. Every road is at least as long as the straight line
  between its cities (checked when loading), and the straight line obeys the triangle inequality.
* time: ``h(n) = haversine(n, goal) / MAX_SPEED * 60``. No road is faster than a straight line at
  the top speed limit, and every traffic factor is >= 1.0.

GBFS uses the same h(n) but ignores g(n). Time-mode h is distance-mode h times a constant, so GBFS
expands cities in the same order in every mode and scenario. That is expected, not a bug.
"""

from collections.abc import Callable, Mapping

from kosovo_route_finder.config import MAX_SPEED
from kosovo_route_finder.enums import CostMode
from kosovo_route_finder.geo import haversine_km
from kosovo_route_finder.graph import City

Heuristic = Callable[[str], float]


def make_heuristic(cities: Mapping[str, City], goal: str, mode: CostMode) -> Heuristic:
    """Return h(n) for ``goal``. Values are precomputed, so each call is a dict lookup.

    ``cities`` can be ``RoadNetwork.cities`` or ``SearchGraph.cities``.
    """
    if goal not in cities:
        raise ValueError(f"unknown goal city {goal!r}")
    g = cities[goal]
    scale = 1.0 if mode is CostMode.DISTANCE else 60.0 / MAX_SPEED
    table = {cid: haversine_km(c.lat, c.lon, g.lat, g.lon) * scale for cid, c in cities.items()}
    return table.__getitem__
