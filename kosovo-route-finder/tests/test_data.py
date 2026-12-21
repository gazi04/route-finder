"""Sanity checks on the raw data files (data/*.json), independent of the loader."""

import json
from collections import deque
from pathlib import Path
from typing import Any

import pytest

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

ROAD_TYPES = {"highway", "main", "regional"}
TRAFFIC_LEVELS = {"low", "medium", "high"}
SOURCES = {"osrm", "manual", "placeholder"}
MAX_ROADS_PER_PAIR = 3
# Rough bounding box around Kosovo, to catch swapped or mistyped coordinates.
LAT_RANGE = (41.8, 43.3)
LON_RANGE = (20.0, 21.8)


def _load(name: str) -> list[dict[str, Any]]:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cities() -> list[dict[str, Any]]:
    return _load("cities.json")


@pytest.fixture(scope="module")
def pairs() -> list[dict[str, Any]]:
    return _load("road_pairs.json")


@pytest.fixture(scope="module")
def roads() -> list[dict[str, Any]]:
    return _load("roads.json")


def _pair_key(item: dict[str, Any]) -> frozenset[str]:
    return frozenset((item["from"], item["to"]))


def test_cities_shape(cities: list[dict[str, Any]]) -> None:
    assert len(cities) == 30
    ids = [c["id"] for c in cities]
    names = [c["name"] for c in cities]
    assert len(set(ids)) == len(ids), "duplicate city id"
    assert len(set(names)) == len(names), "duplicate city name"
    for c in cities:
        assert set(c) == {"id", "name", "lat", "lon"}
        assert c["id"].isascii(), c["id"]
        assert c["id"] == c["id"].lower(), c["id"]
        assert LAT_RANGE[0] <= c["lat"] <= LAT_RANGE[1], c["id"]
        assert LON_RANGE[0] <= c["lon"] <= LON_RANGE[1], c["id"]


def test_pairs_shape(cities: list[dict[str, Any]], pairs: list[dict[str, Any]]) -> None:
    city_ids = {c["id"] for c in cities}
    assert len(pairs) == 47
    assert len({p["id"] for p in pairs}) == len(pairs), "duplicate pair id"
    assert len({_pair_key(p) for p in pairs}) == len(pairs), "same city pair listed twice"
    for p in pairs:
        assert p["from"] in city_ids, p["id"]
        assert p["to"] in city_ids, p["id"]
        assert p["from"] != p["to"], p["id"]
        assert p["id"] == f"{p['from']}-{p['to']}"
        assert p["type"] in ROAD_TYPES, p["id"]
        assert p["base_traffic"] in TRAFFIC_LEVELS, p["id"]


def test_roads_shape(cities: list[dict[str, Any]], roads: list[dict[str, Any]]) -> None:
    city_ids = {c["id"] for c in cities}
    assert len({r["id"] for r in roads}) == len(roads), "duplicate road id"
    per_pair: dict[frozenset[str], int] = {}
    for r in roads:
        assert r["from"] in city_ids, r["id"]
        assert r["to"] in city_ids, r["id"]
        assert r["from"] != r["to"], r["id"]
        assert r["type"] in ROAD_TYPES, r["id"]
        assert r["base_traffic"] in TRAFFIC_LEVELS, r["id"]
        assert r["source"] in SOURCES, r["id"]
        assert r["km"] is None or r["km"] > 0, r["id"]
        if r["source"] == "placeholder":
            assert r["km"] is None, r["id"]
        per_pair[_pair_key(r)] = per_pair.get(_pair_key(r), 0) + 1
    assert max(per_pair.values()) <= MAX_ROADS_PER_PAIR


def test_every_pair_has_a_road(pairs: list[dict[str, Any]], roads: list[dict[str, Any]]) -> None:
    road_keys = {_pair_key(r) for r in roads}
    pair_keys = {_pair_key(p) for p in pairs}
    assert pair_keys == road_keys, "roads.json and road_pairs.json cover different city pairs"


def test_road_network_is_connected(
    cities: list[dict[str, Any]], roads: list[dict[str, Any]]
) -> None:
    adjacency: dict[str, set[str]] = {c["id"]: set() for c in cities}
    for r in roads:
        adjacency[r["from"]].add(r["to"])
        adjacency[r["to"]].add(r["from"])
    start = cities[0]["id"]
    seen = {start}
    queue = deque([start])
    while queue:
        for nxt in adjacency[queue.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    assert seen == set(adjacency), f"unreachable: {sorted(set(adjacency) - seen)}"
