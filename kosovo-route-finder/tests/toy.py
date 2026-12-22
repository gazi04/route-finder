"""Small hand-made networks for tests."""

from typing import Any

from kosovo_route_finder.graph import RoadNetwork, build_network


def city(cid: str, lat: float, lon: float) -> dict[str, Any]:
    return {"id": cid, "name": cid.title(), "lat": lat, "lon": lon}


def road(
    rid: str,
    a: str,
    b: str,
    km: float | None,
    road_type: str = "main",
    traffic: str = "low",
) -> dict[str, Any]:
    return {
        "id": rid,
        "from": a,
        "to": b,
        "km": km,
        "type": road_type,
        "base_traffic": traffic,
        "source": "manual" if km is not None else "placeholder",
    }


def parallel_roads_network() -> RoadNetwork:
    """Ferizaj (a big city) and Kaçanik joined by a long quiet highway and a short busy road.

    About 3.3 km apart in a straight line. Expected cheapest road:
      distance          -> old (10 km < 24 km)
      time, no traffic  -> old (7.5 min < 13.1 min)
      time, normal      -> highway (13.1 min < 15.0 min: old road is 'high' traffic)
      time, rush hour   -> old (highway low->medium 18.3 min > old stays high 15.0 min)
    """
    return build_network(
        [city("ferizaj", 42.370, 21.155), city("kacanik", 42.400, 21.155)],
        [
            road("ferizaj-kacanik-1", "ferizaj", "kacanik", 24.0, "highway", "low"),
            road("ferizaj-kacanik-2", "ferizaj", "kacanik", 10.0, "main", "high"),
        ],
    )


def gbfs_trap_network() -> RoadNetwork:
    """GBFS is lured by city A, which is close to G in a straight line but far by road.

    Straight-line distances to G: A about 3.6 km, B about 10 km, so GBFS expands A first.
      GBFS: S -> A -> G = 15 + 40 = 55 km
      A*:   S -> B -> G = 10.5 + 11 = 21.5 km (optimal)
    """
    return build_network(
        [
            city("s", 42.00, 21.00),
            city("a", 42.02, 21.17),
            city("b", 41.95, 21.10),
            city("g", 42.00, 21.20),
        ],
        [
            road("s-a-1", "s", "a", 15.0),
            road("a-g-1", "a", "g", 40.0),
            road("s-b-1", "s", "b", 10.5),
            road("b-g-1", "b", "g", 11.0),
        ],
    )
