"""The heuristics must be admissible and consistent in every mode and scenario (spec §5.4)."""

import math

import pytest

from kosovo_route_finder.config import MAX_SPEED
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork, make_view
from kosovo_route_finder.heuristics import make_heuristic
from reference import ALL_CONFIGS, CONFIG_IDS, dijkstra
from toy import parallel_roads_network

EPS = 1e-9


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_admissible_for_every_node_and_goal(
    network: RoadNetwork, mode: CostMode, scenario: Scenario
) -> None:
    """h(n) <= true optimal cost from n to goal, for all 30 x 30 (node, goal) pairs."""
    view = make_view(network, mode, scenario)
    for goal in view.nodes:
        h = make_heuristic(network.cities, goal, mode)
        true_cost = dijkstra(view, goal)  # undirected graph: dist(goal, n) == dist(n, goal)
        for node in view.nodes:
            assert h(node) <= true_cost[node] + EPS, (node, goal)


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_consistent_on_every_edge(network: RoadNetwork, mode: CostMode, scenario: Scenario) -> None:
    """h(u) <= c(u, v) + h(v) for every edge and goal. A* with an explored set relies on it."""
    view = make_view(network, mode, scenario)
    for goal in view.nodes:
        h = make_heuristic(network.cities, goal, mode)
        for u in view.nodes:
            for v in view.neighbors(u):
                assert h(u) <= view.cost(u, v) + h(v) + EPS, (u, v, goal)


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_admissible_with_parallel_roads(mode: CostMode, scenario: Scenario) -> None:
    net = parallel_roads_network()
    view = make_view(net, mode, scenario)
    h = make_heuristic(net.cities, "kacanik", mode)
    assert h("ferizaj") <= view.cost("ferizaj", "kacanik") + EPS


@pytest.mark.parametrize("mode", list(CostMode))
def test_zero_at_goal(network: RoadNetwork, mode: CostMode) -> None:
    for goal in network.cities:
        assert make_heuristic(network.cities, goal, mode)(goal) == 0.0


def test_time_heuristic_is_scaled_distance(network: RoadNetwork) -> None:
    """Why GBFS ignores traffic: time h is distance h times a constant."""
    dist_h = make_heuristic(network.cities, "prizren", CostMode.DISTANCE)
    time_h = make_heuristic(network.cities, "prizren", CostMode.TIME)
    for node in network.cities:
        assert time_h(node) == pytest.approx(dist_h(node) * 60 / MAX_SPEED)


def test_distance_heuristic_is_straight_line(network: RoadNetwork) -> None:
    h = make_heuristic(network.cities, "prizren", CostMode.DISTANCE)
    assert h("prishtine") == pytest.approx(network.straight_km("prishtine", "prizren"))


def test_unknown_goal_rejected(network: RoadNetwork) -> None:
    with pytest.raises(ValueError, match="unknown goal"):
        make_heuristic(network.cities, "atlantis", CostMode.DISTANCE)


def test_unknown_node_raises(network: RoadNetwork) -> None:
    h = make_heuristic(network.cities, "prizren", CostMode.DISTANCE)
    with pytest.raises(KeyError):
        h("atlantis")


def test_heuristic_finite_everywhere(network: RoadNetwork) -> None:
    for mode in CostMode:
        h = make_heuristic(network.cities, "leposaviq", mode)
        assert all(math.isfinite(h(n)) for n in network.cities)
