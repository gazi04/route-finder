"""Shared fixtures."""

import pytest

from kosovo_route_finder.graph import RoadNetwork, load_network


@pytest.fixture(scope="session")
def network() -> RoadNetwork:
    """The real network from ``data/``."""
    return load_network()


@pytest.fixture(scope="session")
def ordered_pairs(network: RoadNetwork) -> list[tuple[str, str]]:
    """All 870 (start, goal) pairs with start != goal (D-016)."""
    ids = sorted(network.cities)
    return [(s, g) for s in ids for g in ids if s != g]
