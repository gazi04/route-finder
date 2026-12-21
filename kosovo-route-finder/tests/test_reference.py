"""Check the test oracle itself against networkx, an independent implementation (D-025).

networkx is a dev-only dependency and is never imported by the package.
"""

import math

import networkx as nx
import pytest

from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork, SearchGraph, make_view
from reference import ALL_CONFIGS, CONFIG_IDS, dijkstra, hop_counts


def _to_networkx(view: SearchGraph) -> nx.Graph:
    g = nx.Graph()
    g.add_nodes_from(view.nodes)
    for u in view.nodes:
        for v in view.neighbors(u):
            g.add_edge(u, v, weight=view.cost(u, v))
    return g


@pytest.mark.parametrize(("mode", "scenario"), ALL_CONFIGS, ids=CONFIG_IDS)
def test_dijkstra_matches_networkx(
    network: RoadNetwork, mode: CostMode, scenario: Scenario
) -> None:
    view = make_view(network, mode, scenario)
    expected = dict(nx.all_pairs_dijkstra_path_length(_to_networkx(view)))
    for source in view.nodes:
        ours = dijkstra(view, source)
        for target in view.nodes:
            assert ours[target] == pytest.approx(expected[source][target])


def test_hop_counts_match_networkx(network: RoadNetwork) -> None:
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL)
    expected = dict(nx.all_pairs_shortest_path_length(_to_networkx(view)))
    for source in view.nodes:
        assert hop_counts(view, source) == expected[source]


def test_unreachable_is_infinite(network: RoadNetwork) -> None:
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL, {"mitrovice-leposaviq-1"})
    assert dijkstra(view, "prishtine")["leposaviq"] == math.inf
    assert hop_counts(view, "prishtine")["leposaviq"] == math.inf
