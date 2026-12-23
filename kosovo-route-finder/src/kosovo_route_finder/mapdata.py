"""Shapes for drawing the map: road geometry and the country border (Phase 4, D-039).

Both files are optional. A missing or unreadable file gives an empty result and one warning,
so the map still draws: roads fall back to straight lines and the border is left out. The search
never uses these shapes; they are only for display. Points are ``(lon, lat)``, as in the data.
"""

import json
import logging
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Any

from kosovo_route_finder.config import DATA_DIR
from kosovo_route_finder.graph import City, Road

logger = logging.getLogger(__name__)

Point = tuple[float, float]
Shape = tuple[Point, ...]

GEOMETRY_FILE = "road_geometry.json"
BORDER_FILE = "kosovo_border.geojson"

_EMPTY: Mapping[str, Shape] = MappingProxyType({})


def _read_json(path: Path) -> Any | None:
    """Parsed JSON, or ``None`` (with a warning) when the file is missing or unreadable."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        logger.warning("%s not found; the map is drawn without it", path)
    except (OSError, ValueError) as err:
        logger.warning("cannot read %s (%s); the map is drawn without it", path, err)
    return None


def _points(raw: Sequence[Sequence[float]]) -> Shape:
    return tuple((float(p[0]), float(p[1])) for p in raw)


def load_road_geometry(data_dir: Path | None = None) -> Mapping[str, Shape]:
    """Road id -> its shape, from ``road_geometry.json`` (written by ``tools/fetch_roads.py``)."""
    path = (DATA_DIR if data_dir is None else data_dir) / GEOMETRY_FILE
    raw = _read_json(path)
    if raw is None:
        return _EMPTY
    try:
        shapes = {str(road_id): _points(points) for road_id, points in raw.items()}
    except (AttributeError, TypeError, ValueError, IndexError) as err:
        logger.warning("%s has an unexpected layout (%s); roads are drawn straight", path, err)
        return _EMPTY
    return MappingProxyType(shapes)


def _outer_rings(geometry: Mapping[str, Any]) -> list[Shape]:
    """Outer ring of each polygon; holes are ignored (Kosovo's outline has none)."""
    kind, coords = geometry["type"], geometry["coordinates"]
    if kind == "Polygon":
        return [_points(coords[0])]
    if kind == "MultiPolygon":
        return [_points(polygon[0]) for polygon in coords]
    raise ValueError(f"unsupported geometry type {kind!r}")


def load_border(data_dir: Path | None = None) -> tuple[Shape, ...]:
    """Outer rings of the country outline, from ``kosovo_border.geojson`` (a FeatureCollection)."""
    path = (DATA_DIR if data_dir is None else data_dir) / BORDER_FILE
    raw = _read_json(path)
    if raw is None:
        return ()
    try:
        return tuple(ring for f in raw["features"] for ring in _outer_rings(f["geometry"]))
    except (KeyError, TypeError, ValueError, IndexError) as err:
        logger.warning("%s has an unexpected layout (%s); the map is drawn without it", path, err)
        return ()


def road_shape(road: Road, geometry: Mapping[str, Shape], cities: Mapping[str, City]) -> Shape:
    """The road's stored shape, or the straight line between its cities when it has none
    (geometry file missing, or older than ``roads.json``)."""
    shape = geometry.get(road.id)
    if shape is not None and len(shape) >= 2:
        return shape
    a, b = cities[road.a], cities[road.b]
    return ((a.lon, a.lat), (b.lon, b.lat))
