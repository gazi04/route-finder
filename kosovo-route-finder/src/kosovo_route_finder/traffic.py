"""Traffic scenarios and travel time per road (spec §5.1-§5.2)."""

from kosovo_route_finder.config import BIG_CITIES, SPEEDS, TRAFFIC_FACTORS
from kosovo_route_finder.enums import RoadType, Scenario, TrafficLevel

_ONE_LEVEL_UP: dict[TrafficLevel, TrafficLevel] = {
    TrafficLevel.LOW: TrafficLevel.MEDIUM,
    TrafficLevel.MEDIUM: TrafficLevel.HIGH,
    TrafficLevel.HIGH: TrafficLevel.HIGH,
}


def traffic_level(
    base: TrafficLevel, endpoints: tuple[str, str], scenario: Scenario
) -> TrafficLevel | None:
    """Traffic level of a road under ``scenario``; ``None`` means no traffic at all.

    Rush hour raises the level by one for every road touching a big city.
    """
    if scenario is Scenario.NO_TRAFFIC:
        return None
    if scenario is Scenario.RUSH_HOUR and not BIG_CITIES.isdisjoint(endpoints):
        return _ONE_LEVEL_UP[base]
    return base


def traffic_factor(base: TrafficLevel, endpoints: tuple[str, str], scenario: Scenario) -> float:
    """Travel-time multiplier (>= 1.0) of a road under ``scenario``."""
    level = traffic_level(base, endpoints, scenario)
    return 1.0 if level is None else TRAFFIC_FACTORS[level]


def edge_minutes(
    km: float,
    road_type: RoadType,
    base: TrafficLevel,
    endpoints: tuple[str, str],
    scenario: Scenario,
) -> float:
    """Travel time in minutes: ``km / speed(type) * traffic_factor * 60``."""
    return km / SPEEDS[road_type] * traffic_factor(base, endpoints, scenario) * 60.0
