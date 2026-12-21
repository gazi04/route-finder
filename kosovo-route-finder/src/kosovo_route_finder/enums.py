"""String enums shared across the package. Values match the strings used in the JSON data."""

from enum import StrEnum


class RoadType(StrEnum):
    """Road class; decides the speed limit used in time mode."""

    HIGHWAY = "highway"
    MAIN = "main"
    REGIONAL = "regional"


class TrafficLevel(StrEnum):
    """Traffic level of a road; decides the traffic factor in time mode."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RoadSource(StrEnum):
    """Where a road's km value comes from."""

    OSRM = "osrm"
    MANUAL = "manual"
    PLACEHOLDER = "placeholder"


class CostMode(StrEnum):
    """What the search minimises."""

    DISTANCE = "distance"
    TIME = "time"


class Scenario(StrEnum):
    """Traffic scenario (spec §5.2)."""

    NO_TRAFFIC = "no_traffic"
    NORMAL = "normal"
    RUSH_HOUR = "rush_hour"


class Status(StrEnum):
    """Outcome of a search."""

    FOUND = "found"
    NO_PATH = "no_path"
    LIMIT = "limit"


class Event(StrEnum):
    """Kind of a trace step."""

    EXPAND = "expand"
    BACKTRACK = "backtrack"
    GOAL = "goal"
