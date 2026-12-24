"""Every Albanian text of the report's charts and tables, in one place (D-008).

Keys are the English names used by ``experiments``. To correct a word, change it here and run the
experiments again. Algorithm names and city names are the same in both languages.

One term per idea: *rrugë* is a road between two neighbouring cities, *itinerar* is a whole route.
"""

import math
from collections.abc import Mapping
from types import MappingProxyType

from kosovo_route_finder.display import NO_VALUE

#: Between thousands; it never breaks across two lines.
THOUSANDS_SEPARATOR = "\u00a0"

CONFIG_LABELS: Mapping[str, str] = MappingProxyType(
    {
        "distance": "Sipas distancës",
        "time_no_traffic": "Sipas kohës, pa trafik",
        "time_normal": "Sipas kohës, trafik normal",
        "time_rush_hour": "Sipas kohës, trafik i rënduar",
    }
)

#: Column headers of every table in ``experiments``.
COLUMN_LABELS: Mapping[str, str] = MappingProxyType(
    {
        # what a row is about
        "config": "Konfigurimi",
        "algorithm": "Algoritmi",
        "pairs": "Çifte qytetesh",
        "hops": "Largësia (numri më i vogël i rrugëve)",
        "start": "Nisja",
        "goal": "Destinacioni",
        "city": "Qyteti",
        # work
        "nodes_expanded": "Qytete të zgjeruara",
        "expanded_mean": "Qytete të zgjeruara (mesatarja)",
        "expanded_median": "Qytete të zgjeruara (mediana)",
        "expanded_max": "Qytete të zgjeruara (maksimumi)",
        "re_expansions": "Rizgjerime",
        "re_expanded_mean": "Rizgjerime (mesatarja)",
        "re_expanded_median": "Rizgjerime (mediana)",
        "max_memory": "Memoria maksimale (qytete)",
        "memory_mean": "Memoria maksimale, mesatarja (qytete)",
        "memory_max": "Memoria maksimale, maksimumi (qytete)",
        "runtime_ms_mean": "Koha e ekzekutimit, mesatarja (ms)",
        "runtime_ms_median": "Koha e ekzekutimit, mediana (ms)",
        "median_vs_gbfs": "Mediana ndaj GBFS (herë)",
        # quality
        "non_optimal": "Itinerarë jooptimalë",
        "non_optimal_pct": "Itinerarë jooptimalë (%)",
        "extra_pct": "Kosto shtesë (%)",
        "extra_pct_mean": "Kosto shtesë, të gjitha çiftet (%)",
        "extra_pct_mean_worse": "Kosto shtesë, vetëm jooptimalët (%)",
        "extra_pct_max": "Kosto shtesë më e madhe (%)",
        "optimal": "Optimalë",
        "worse_0_10": "deri 10%",
        "worse_10_25": "10–25%",
        "worse_25_50": "25–50%",
        "worse_50_100": "50–100%",
        "worse_over_100": "mbi 100%",
        # traffic and direction
        "before": "Nga",
        "after": "Në",
        "changed": "Itinerarë të ndryshuar",
        "changed_pct": "Itinerarë të ndryshuar (%)",
        "different_cost": "Kosto e ndryshme sipas drejtimit",
        "one_way_optimal": "Optimalë vetëm në një drejtim",
        "difference_max": "Diferenca më e madhe (km ose min)",
        # cut-off cities
        "closed_roads": "Rrugë të mbyllura",
        "status": "Përfundimi",
        # example cases
        "case": "Rasti",
        "role": "Kërkimi",
        "value": "Vlera",
        "route": "Itinerari",
        "path_roads": "Rrugët",
        "path_edges": "Numri i rrugëve",
        "path_km": "Distanca (km)",
        "path_minutes": "Koha (min)",
        # step by step
        "step": "Hapi",
        "event": "Veprimi",
        "g": "g",
        "h": "h",
        "f": "f",
        "frontier": "Fronti i kërkimit, sipas radhës",
    }
)

CASE_LABELS: Mapping[str, str] = MappingProxyType(
    {
        "gbfs_worst": "GBFS në rastin më të keq",
        "rush_hour": "Trafiku i rënduar ndryshon itinerarin e A*",
        "rbfs_repeats": "RBFS e përsërit punën",
        "bfs_longer": "Më pak rrugë, por më shumë kilometra",
        "gbfs_best": "GBFS në rastin më të mirë",
    }
)

#: Which search of a case a row shows (``experiments.cases_table``).
ROLE_LABELS: Mapping[str, str] = MappingProxyType(
    {"case": "Rasti", "reverse": "Drejtimi i kundërt", "before": "Në trafik normal"}
)

#: Keys are ``enums.Status`` values.
STATUS_LABELS: Mapping[str, str] = MappingProxyType(
    {
        "found": "U gjet itinerari",
        "no_path": "U vërtetua se nuk ka itinerar",
        "limit": "U ndal te limiti",
    }
)

#: Keys are ``enums.Event`` values.
EVENT_LABELS: Mapping[str, str] = MappingProxyType(
    {"expand": "Zgjerim", "backtrack": "Kthim prapa", "goal": "Mbërritje në destinacion"}
)

#: Axis titles and legend entries that aren't a column of a table.
CHART_LABELS: Mapping[str, str] = MappingProxyType(
    {
        "mean": "Mesatarja",
        "median": "Mediana",
        "log_scale": "shkallë logaritmike",
        "runtime": "Koha e ekzekutimit (ms)",
        "pairs_pct": "Çiftet e qyteteve (%)",
    }
)

#: Before a table's number.
TABLE_WORD = "Tabela"

#: Captions of the tables in ``tables.docx``, in order.
TABLE_CAPTIONS: Mapping[str, str] = MappingProxyType(
    {
        "work": "Puna dhe memoria sipas algoritmit",
        "quality": "Cilësia e itinerarit sipas algoritmit",
        "bands": "Sa më i kushtueshëm është itinerari se ai optimal (numri i çifteve)",
        "traffic": "Sa itinerarë ndryshojnë kur ndryshon trafiku",
        "directions": "Krahasimi i dy drejtimeve midis të njëjtave qytete",
        "runtime": "Koha e ekzekutimit",
        "cutoff": "Kërkimi i një qyteti të shkëputur nga rrjeti rrugor",
        "cases": "Pesë shembuj",
        "case_steps": "GBFS dhe A* hap pas hapi në rastin e parë",
    }
)


def number(value: float, decimals: int = 0) -> str:
    """A number the Albanian way: ``11 136`` and ``18,6``. A missing value is a dash."""
    if math.isnan(value):
        return NO_VALUE
    text = f"{value:,.{decimals}f}"
    if not text.strip("-0.,"):
        text = text.lstrip("-")  # a tiny negative number rounds to "-0.0"
    return text.translate(str.maketrans({",": THOUSANDS_SEPARATOR, ".": ","}))
