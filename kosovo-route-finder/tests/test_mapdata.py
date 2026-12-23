"""Loading the map shapes: road geometry and the border, both optional."""

import json
import logging
from pathlib import Path
from typing import Any

import pytest

from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.mapdata import (
    BORDER_FILE,
    GEOMETRY_FILE,
    load_border,
    load_road_geometry,
    road_shape,
)

SQUARE = [[21.0, 42.0], [21.1, 42.0], [21.1, 42.1], [21.0, 42.1], [21.0, 42.0]]
HOLE = [[21.02, 42.02], [21.03, 42.02], [21.03, 42.03], [21.02, 42.02]]


def _write(tmp_path: Path, name: str, content: Any) -> Path:
    text = content if isinstance(content, str) else json.dumps(content)
    (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def _collection(*geometries: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "properties": {}, "geometry": g} for g in geometries],
    }


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]


# --- the real files -------------------------------------------------------------------------------
def test_real_geometry_covers_every_road(network: RoadNetwork) -> None:
    geometry = load_road_geometry()
    assert set(geometry) == set(network.roads)
    assert all(len(shape) >= 2 for shape in geometry.values())


def test_real_border_is_one_ring_around_kosovo() -> None:
    [ring] = load_border()
    assert len(ring) > 100
    assert ring[0] == ring[-1], "a closed ring"
    lons, lats = [p[0] for p in ring], [p[1] for p in ring]
    assert 20.0 <= min(lons) < max(lons) <= 21.8
    assert 41.8 <= min(lats) < max(lats) <= 43.3


# --- road geometry --------------------------------------------------------------------------------
def test_geometry_file_is_read(tmp_path: Path) -> None:
    _write(tmp_path, GEOMETRY_FILE, {"x-y-1": [[21, 42], [21.5, 42.5]]})
    assert load_road_geometry(tmp_path) == {"x-y-1": ((21.0, 42.0), (21.5, 42.5))}


def test_missing_geometry_gives_empty_and_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        assert load_road_geometry(tmp_path) == {}
    [message] = _warnings(caplog)
    assert "not found" in message


@pytest.mark.parametrize(
    "content", ["{not json", json.dumps([1, 2]), json.dumps({"x-y-1": [[21]]})]
)
def test_bad_geometry_gives_empty(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: str
) -> None:
    _write(tmp_path, GEOMETRY_FILE, content)
    with caplog.at_level(logging.WARNING):
        assert load_road_geometry(tmp_path) == {}
    assert len(_warnings(caplog)) == 1


# --- border ---------------------------------------------------------------------------------------
def test_polygon_border_keeps_the_outer_ring_only(tmp_path: Path) -> None:
    _write(tmp_path, BORDER_FILE, _collection({"type": "Polygon", "coordinates": [SQUARE, HOLE]}))
    [ring] = load_border(tmp_path)
    assert ring == tuple((x, y) for x, y in SQUARE)


def test_multipolygon_border_gives_one_ring_per_polygon(tmp_path: Path) -> None:
    shifted = [[x + 1, y] for x, y in SQUARE]
    geometry = {"type": "MultiPolygon", "coordinates": [[SQUARE, HOLE], [shifted]]}
    _write(tmp_path, BORDER_FILE, _collection(geometry))
    rings = load_border(tmp_path)
    assert [r[0] for r in rings] == [(21.0, 42.0), (22.0, 42.0)]


def test_missing_border_gives_nothing_and_one_warning(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        assert load_border(tmp_path) == ()
    [message] = _warnings(caplog)
    assert "not found" in message


@pytest.mark.parametrize(
    "content",
    [
        "{not json",
        json.dumps({"type": "Feature"}),
        json.dumps(_collection({"type": "LineString", "coordinates": SQUARE})),
    ],
    ids=["invalid-json", "no-features", "not-a-polygon"],
)
def test_bad_border_gives_nothing(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, content: str
) -> None:
    _write(tmp_path, BORDER_FILE, content)
    with caplog.at_level(logging.WARNING):
        assert load_border(tmp_path) == ()
    assert len(_warnings(caplog)) == 1


# --- road_shape -----------------------------------------------------------------------------------
def test_road_shape_uses_the_stored_shape(network: RoadNetwork) -> None:
    road = network.roads["ferizaj-kacanik-1"]
    geometry = load_road_geometry()
    assert road_shape(road, geometry, network.cities) == geometry[road.id]


@pytest.mark.parametrize("stored", [None, ((21.0, 42.0),)], ids=["missing", "single-point"])
def test_road_shape_falls_back_to_a_straight_line(
    network: RoadNetwork, stored: tuple[tuple[float, float], ...] | None
) -> None:
    road = network.roads["ferizaj-kacanik-1"]
    geometry = {} if stored is None else {road.id: stored}
    a, b = network.cities[road.a], network.cities[road.b]
    assert road_shape(road, geometry, network.cities) == ((a.lon, a.lat), (b.lon, b.lat))
