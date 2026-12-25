"""All tunable constants in one place (spec §10)."""

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType

from kosovo_route_finder.enums import RoadType, Scenario, TrafficLevel

#: Project data directory (``kosovo-route-finder/data``); valid for the editable install.
DATA_DIR: Path = Path(__file__).resolve().parents[2] / "data"

#: Where the experiments write their results (tracked in git).
RESULTS_DIR: Path = DATA_DIR.with_name("results")

#: Mean Earth radius (IUGG), km.
EARTH_RADIUS_KM: float = 6371.0088

#: Speed limits per road type, km/h (spec §4.2).
SPEEDS: Mapping[RoadType, float] = MappingProxyType(
    {RoadType.HIGHWAY: 110.0, RoadType.MAIN: 80.0, RoadType.REGIONAL: 60.0}
)

#: Fastest possible speed; the time-mode heuristic divides by it (spec §5.4).
MAX_SPEED: float = max(SPEEDS.values())

#: Travel-time multiplier per traffic level (spec §5.2).
TRAFFIC_FACTORS: Mapping[TrafficLevel, float] = MappingProxyType(
    {TrafficLevel.LOW: 1.0, TrafficLevel.MEDIUM: 1.4, TrafficLevel.HIGH: 2.0}
)

#: Cities whose roads get one traffic level higher in rush hour (spec §5.2).
BIG_CITIES: frozenset[str] = frozenset(
    {"prishtine", "prizren", "ferizaj", "gjilan", "mitrovice", "peje", "gjakove"}
)

#: Placeholder km = straight-line distance x this factor, rounded up (spec §4.2).
PLACEHOLDER_FACTOR: float = 1.25

#: At most this many parallel roads per city pair (D-022).
MAX_ROADS_PER_PAIR: int = 3

#: Scenario used for ``path_minutes`` when optimising by distance (D-018).
DISTANCE_MODE_MINUTES_SCENARIO: Scenario = Scenario.NORMAL

#: RBFS safety cap: an unreachable goal makes RBFS enumerate all simple paths.
RBFS_MAX_EXPANSIONS: int = 200_000

#: Trace recording stops after this many steps; counters keep running.
MAX_TRACE_STEPS: int = 5_000

# --- colours (spec §7.2: the same colours across the whole app and the charts) -----------------

#: One fixed colour per algorithm: map routes, app charts and report charts. Keys are the names in
#: ``algorithms.ALGORITHMS`` (kept as strings here: importing the registry would be circular).
ALGORITHM_COLORS: Mapping[str, str] = MappingProxyType(
    {"GBFS": "#d62728", "A*": "#1f77b4", "RBFS": "#7b2cbf", "BFS": "#2ca02c"}
)

#: Road colour per traffic level in time mode (green / orange / red).
TRAFFIC_COLORS: Mapping[TrafficLevel, str] = MappingProxyType(
    {TrafficLevel.LOW: "#2ca02c", TrafficLevel.MEDIUM: "#ff7f0e", TrafficLevel.HIGH: "#d62728"}
)

#: Road colour in distance mode and with no traffic.
NO_TRAFFIC_COLOR: str = "#9e9e9e"

#: Closed roads (drawn dashed).
CLOSED_COLOR: str = "#d62728"

#: City markers in the step replay: already expanded (grey fill), waiting in the frontier (yellow
#: ring) and the city of the current step (orange).
EXPLORED_COLOR: str = "#9e9e9e"
FRONTIER_COLOR: str = "#fbc02d"
CURRENT_COLOR: str = "#ff6d00"

#: Background of the optimal rows in the comparison table.
OPTIMAL_COLOR: str = "#e8f5e9"
