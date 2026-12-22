"""OSRM-shaped responses built in code, for testing ``tools/fetch_roads.py`` without the network.

The shape follows the OSRM v5 ``/route`` API with ``steps=true&overview=full&geometries=geojson``:
only the fields the tool reads are filled in.
"""

import itertools
from collections.abc import Sequence
from typing import Any

from kosovo_route_finder.geo import haversine_km

Coord = tuple[float, float]  # (lon, lat)

#: Toy cities about 16.5 km apart on one parallel, plus one far to the north.
A: dict[str, Any] = {"id": "a", "name": "Aville", "lat": 42.0, "lon": 21.0}
B: dict[str, Any] = {"id": "b", "name": "Btown", "lat": 42.0, "lon": 21.2}
FAR: dict[str, Any] = {"id": "far", "name": "Farburg", "lat": 42.3, "lon": 21.1}
#: Half a km north of the A-B line at its middle, where a straight route has no vertex.
MID: dict[str, Any] = {"id": "mid", "name": "Midway", "lat": 42.005, "lon": 21.1}

#: Straight A -> B, a vertex every 0.02 degrees of longitude (10 segments).
STRAIGHT: list[Coord] = [(round(21.0 + 0.02 * i, 2), 42.0) for i in range(11)]
#: STRAIGHT with its middle vertex moved: 8 of 10 segments shared (80 %).
DETOUR: list[Coord] = [*STRAIGHT[:5], (21.1, 42.003), *STRAIGHT[6:]]
#: A separate road to the south: no segment shared.
SOUTH: list[Coord] = [(21.0, 42.0), (21.05, 41.97), (21.1, 41.96), (21.15, 41.97), (21.2, 42.0)]
#: Another separate road, further south.
FAR_SOUTH: list[Coord] = [(21.0, 42.0), (21.05, 41.93), (21.15, 41.93), (21.2, 42.0)]
#: Another one to the north.
NORTH: list[Coord] = [(21.0, 42.0), (21.05, 42.03), (21.15, 42.03), (21.2, 42.0)]


def length_km(coords: Sequence[Coord]) -> float:
    return sum(haversine_km(a[1], a[0], b[1], b[0]) for a, b in itertools.pairwise(coords))


def route(
    coords: Sequence[Coord],
    *,
    refs: Sequence[tuple[str | None, float]] = (("M2", 1.0),),
    motorway: bool = False,
    km: float | None = None,
    minutes: float | None = None,
    step_coords: Sequence[Sequence[Coord]] | None = None,
) -> dict[str, Any]:
    """One OSRM route; ``refs`` lists (ref, share of the distance), one step each.

    ``step_coords`` gives each step its own shape (one list per ref), as real OSRM steps have;
    without it the steps have no geometry.

    ``km`` defaults to the drawn length × 1.1, like a real road that winds a little.
    """
    distance = (length_km(coords) * 1.1 if km is None else km) * 1000
    steps: list[dict[str, Any]] = [
        {
            "distance": distance * share,
            "ref": ref,
            "intersections": [{"classes": ["motorway"]} if motorway else {}],
        }
        for ref, share in refs
    ]
    if step_coords is not None:
        for step, part in zip(steps, step_coords, strict=True):
            step["geometry"] = {"type": "LineString", "coordinates": [list(c) for c in part]}
    return {
        "distance": distance,
        "duration": (distance / 1000 if minutes is None else minutes) * 60,
        "geometry": {"type": "LineString", "coordinates": [list(c) for c in coords]},
        "legs": [{"steps": steps}],
    }


def response(*routes: dict[str, Any]) -> dict[str, Any]:
    return {"code": "Ok", "routes": list(routes)}


NO_ROUTE: dict[str, Any] = {"code": "NoRoute", "message": "Impossible route between points"}
