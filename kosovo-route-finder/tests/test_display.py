"""UI text helpers: labels, ordering, result rows and messages."""

import dataclasses

import pytest

from kosovo_route_finder.algorithms import ALGORITHMS
from kosovo_route_finder.config import RBFS_MAX_EXPANSIONS
from kosovo_route_finder.display import (
    ALGORITHM_ORDER,
    MODE_LABELS,
    NO_VALUE,
    SCENARIO_LABELS,
    city_order,
    closure_options,
    fold,
    hop_rows,
    metric_values,
    query_caption,
    road_label,
    route_text,
    status_message,
)
from kosovo_route_finder.enums import CostMode, RoadSource, RoadType, Scenario, Status, TrafficLevel
from kosovo_route_finder.graph import City, Road, RoadNetwork
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_search
from reference import ALL_CONFIGS, CONFIG_IDS


def _search(
    network: RoadNetwork,
    algorithm: str = "A*",
    *,
    start: str = "prishtine",
    goal: str = "prizren",
    mode: CostMode = CostMode.DISTANCE,
    scenario: Scenario = Scenario.NORMAL,
    closed: frozenset[str] | set[str] = frozenset(),
) -> SearchResult:
    return run_search(network, algorithm, start, goal, mode, scenario, closed)


def test_algorithm_order_lists_every_algorithm_gbfs_first() -> None:
    assert sorted(ALGORITHM_ORDER) == sorted(ALGORITHMS)
    assert ALGORITHM_ORDER[0] == "GBFS"


def test_labels_cover_every_enum_value() -> None:
    assert set(MODE_LABELS) == set(CostMode)
    assert set(SCENARIO_LABELS) == set(Scenario)


# --- ordering and labels --------------------------------------------------------------------------
def test_fold_drops_diacritics_and_case() -> None:
    assert fold("Çakor") == "cakor"
    assert fold("Fushë Kosovë") == "fushe kosove"


def test_city_order_ignores_diacritics() -> None:
    """A plain sort puts "Ç" after "Z"; the folded sort keeps it with "C"."""
    cities = {
        "zall": City("zall", "Zall", 42.0, 21.0),
        "cakor": City("cakor", "Çakor", 42.0, 21.0),
        "burim": City("burim", "Burim", 42.0, 21.0),
    }
    assert sorted(c.name for c in cities.values()) == ["Burim", "Zall", "Çakor"]
    assert city_order(cities) == ["burim", "cakor", "zall"]


def test_real_city_order(network: RoadNetwork) -> None:
    order = city_order(network.cities)
    assert sorted(order) == sorted(network.cities)
    assert order.index("kacanik") < order.index("kamenice"), "Kaçanik with the K's"


def test_road_label(network: RoadNetwork) -> None:
    road = network.roads["ferizaj-kacanik-1"]
    assert road_label(road, network.cities) == f"Ferizaj – Kaçanik ({road.ref}, {road.km:.1f} km)"


def test_road_label_without_ref(network: RoadNetwork) -> None:
    road = Road("x", "ferizaj", "kacanik", 19.5, RoadType.MAIN, TrafficLevel.LOW, None,
                RoadSource.MANUAL)  # fmt: skip
    assert road_label(road, network.cities) == "Ferizaj – Kaçanik (19.5 km)"


def test_closure_options_cover_every_road_with_unique_labels(network: RoadNetwork) -> None:
    options = closure_options(network)
    assert sorted(options) == sorted(network.roads)
    labels = [road_label(network.roads[rid], network.cities) for rid in options]
    assert len(set(labels)) == len(labels), "two roads would look the same in the list"
    assert [fold(x) for x in labels] == sorted(fold(x) for x in labels)


# --- results --------------------------------------------------------------------------------------
def test_route_text(network: RoadNetwork) -> None:
    r = _search(network)
    assert route_text(r, network.cities) == " → ".join(network.cities[c].name for c in r.path)
    assert route_text(r, network.cities).startswith("Prishtinë → ")


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_hop_rows_add_up_to_the_result(
    network: RoadNetwork, mode: CostMode, scenario: Scenario
) -> None:
    """Minutes per road follow the result's scenario (Normal in distance mode, D-018)."""
    r = _search(network, start="dragash", goal="leposaviq", mode=mode, scenario=scenario)
    rows = hop_rows(r, network)
    assert len(rows) == r.path_edges
    assert rows[0]["From"] == "Dragash"
    assert rows[-1]["To"] == "Leposaviq"
    assert sum(row["km"] for row in rows) == pytest.approx(r.path_km, abs=0.05 * len(rows) + 1e-9)
    assert sum(row["Minutes"] for row in rows) == pytest.approx(
        r.path_minutes, abs=0.05 * len(rows) + 1e-9
    )


def test_metric_values_found(network: RoadNetwork) -> None:
    r = _search(network, mode=CostMode.TIME, scenario=Scenario.RUSH_HOUR)
    values = metric_values(r)
    assert list(values) == ["Distance", "Travel time", "Cities expanded", "Max memory", "Runtime"]
    assert values["Distance"] == f"{r.path_km:.1f} km"
    assert values["Travel time"] == f"{r.path_minutes:.1f} min"
    assert values["Cities expanded"] == str(r.nodes_expanded)


def test_metric_values_distance_mode_says_normal_traffic(network: RoadNetwork) -> None:
    assert "Travel time (normal traffic)" in metric_values(_search(network))


def test_metric_values_show_re_expansions(network: RoadNetwork) -> None:
    r = _search(network, "RBFS", start="kamenice", goal="decan", mode=CostMode.TIME)
    assert r.re_expansions > 0
    expected = f"{r.nodes_expanded:,} ({r.re_expansions:,} re-expanded)"
    assert metric_values(r)["Cities expanded"] == expected


def test_metric_values_not_found(network: RoadNetwork) -> None:
    closed = {road.id for road in network.roads_by_pair[frozenset(("dragash", "prizren"))]}
    r = _search(network, start="dragash", closed=closed)
    values = metric_values(r)
    assert values["Distance"] == values["Travel time (normal traffic)"] == NO_VALUE


# --- messages -------------------------------------------------------------------------------------
def test_status_message_found_is_none(network: RoadNetwork) -> None:
    assert status_message(_search(network), network.cities) is None


def test_status_message_no_path(network: RoadNetwork) -> None:
    closed = {road.id for road in network.roads_by_pair[frozenset(("dragash", "prizren"))]}
    r = _search(network, start="dragash", goal="prishtine", closed=closed)
    assert r.status is Status.NO_PATH
    assert status_message(r, network.cities) == (
        "No route between Dragash and Prishtinë with the closed roads."
    )


def test_status_message_limit(network: RoadNetwork) -> None:
    """Only the status matters, so a found result relabelled 'limit' saves the 0.6 s cap run."""
    r = dataclasses.replace(_search(network, "RBFS"), status=Status.LIMIT)
    message = status_message(r, network.cities)
    assert message is not None
    assert message.startswith(f"RBFS stopped at its limit of {RBFS_MAX_EXPANSIONS:,} expansions")
    assert "A* or BFS can" in message


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (("GBFS", CostMode.DISTANCE, Scenario.NORMAL, 0),
         "GBFS · Distance (km) · Normal traffic minutes · no roads closed"),
        (("A*", CostMode.TIME, Scenario.RUSH_HOUR, 1),
         "A* · Travel time (min) · Rush hour · 1 road closed"),
        (("RBFS", CostMode.TIME, Scenario.NO_TRAFFIC, 2),
         "RBFS · Travel time (min) · No traffic · 2 roads closed"),
    ],
)  # fmt: skip
def test_query_caption(args: tuple[str, CostMode, Scenario, int], expected: str) -> None:
    assert query_caption(*args) == expected
