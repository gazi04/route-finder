"""One-time tool: real road km from OSRM (step 2b; D-021, D-022, D-035; docs/DATA.md).

Reads ``data/cities.json`` and ``data/road_pairs.json``, asks the public OSRM demo server for up
to 3 routes per city pair, filters out routes that pass through another city or mostly repeat a
road already kept, and writes ``data/roads.json``, ``data/road_geometry.json`` and
``data/roads_review.md``. Author edits go in the optional ``data/road_overrides.json``, which is
applied last, so a rerun keeps them.

Usage (from ``kosovo-route-finder/``)::

    uv run python tools/fetch_roads.py            # offline: build from the cache only
    uv run python tools/fetch_roads.py --fetch    # also fetch the pairs missing from the cache

Raw responses are cached in ``data/raw/osrm/``; delete a file there to fetch that pair again.
The app never imports this module and never goes online. Only city coordinates are sent.
"""

import argparse
import itertools
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from kosovo_route_finder.config import DATA_DIR
from kosovo_route_finder.enums import RoadSource, RoadType, TrafficLevel
from kosovo_route_finder.geo import haversine_km
from kosovo_route_finder.graph import build_network

# --- thresholds (D-022, D-035) ------------------------------------------------------------------
MAX_ALTERNATIVES = 3
OVERLAP_MAX = (
    0.70  # keep a route only if it shares at most this share of its length with each kept road
)
VIA_CITY_RADIUS_KM = 2.0  # a route this close to another city duplicates existing edges
MOTORWAY_SHARE_MIN = 0.5  # share of the distance on motorway-class steps that makes a highway
HIGHWAY_REFS = frozenset({"R6", "R7"})  # Kosovo's motorways; other R refs (R101, ...) are regional
MAIN_REF = re.compile(r"[MN]\d")  # national roads
SIMPLIFY_TOLERANCE_KM = 0.03  # Douglas-Peucker tolerance for road_geometry.json

# --- network rules (DATA.md "Tool rules") -------------------------------------------------------
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
QUERY = "alternatives=3&steps=true&overview=full&geometries=geojson"
USER_AGENT = "kosovo-route-finder/0.1 (university course project)"
REQUEST_INTERVAL_S = 1.0
TIMEOUT_S = 30.0
RETRY_DELAYS_S = (2.0, 4.0, 8.0)  # waits before the 2nd, 3rd and 4th try
RETRY_HTTP_CODES = frozenset({429, 500, 502, 503, 504})

# --- local projection: equirectangular around Kosovo, accurate to well under 1% here ------------
_LAT0 = 42.6
_KM_PER_DEG_LAT = 110.574
_KM_PER_DEG_LON = 111.320 * math.cos(math.radians(_LAT0))

Point = tuple[float, float]  # (lon, lat), as OSRM gives them
Opener = Callable[..., Any]


class FetchError(RuntimeError):
    """OSRM could not be reached, or answered with an unexpected error."""


# --- data ---------------------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Step:
    km: float
    ref: str | None
    motorway: bool
    geometry: tuple[Point, ...] = ()

    @property
    def on_motorway(self) -> bool:
        """On R6/R7 (or marked motorway): such a road skirts towns, it doesn't go through them."""
        return self.motorway or not HIGHWAY_REFS.isdisjoint(normalize_refs(self.ref))


@dataclass(frozen=True, slots=True)
class Route:
    """One OSRM route; ``index`` is its rank in the response (0 = fastest)."""

    index: int
    km: float
    minutes: float
    geometry: tuple[Point, ...]
    steps: tuple[Step, ...]


@dataclass(slots=True)
class Decision:
    route: Route
    kept: bool
    reason: str
    road_id: str | None = None


@dataclass(slots=True)
class PairResult:
    """Everything the tool decided for one pair, for the outputs and the review."""

    pair: Mapping[str, Any]
    straight_km: float
    decisions: list[Decision]
    roads: list[dict[str, Any]]
    geometry: dict[str, list[list[float]]]
    flags: dict[str, list[str]] = field(default_factory=dict)
    note: str | None = None


# --- requests and cache ---------------------------------------------------------------------------
def build_url(a: Mapping[str, Any], b: Mapping[str, Any]) -> str:
    """OSRM route URL from city ``a`` to city ``b`` (OSRM wants lon,lat)."""
    return f"{OSRM_URL}/{a['lon']},{a['lat']};{b['lon']},{b['lat']}?{QUERY}"


class RateLimiter:
    """Keeps at least ``interval`` seconds between requests."""

    def __init__(
        self, interval: float, clock: Callable[[], float], sleep: Callable[[float], None]
    ) -> None:
        self._interval = interval
        self._clock = clock
        self._sleep = sleep
        self._last: float | None = None

    def wait(self) -> None:
        if self._last is not None:
            remaining = self._interval - (self._clock() - self._last)
            if remaining > 0:
                self._sleep(remaining)
        self._last = self._clock()


def fetch(
    url: str,
    *,
    limiter: RateLimiter,
    opener: Opener = urllib.request.urlopen,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """GET one OSRM response.

    OSRM's own errors (``NoRoute`` and the like, HTTP 400 with a JSON body) are returned as they
    are, not retried. 429, 5xx, timeouts and connection errors are retried after each of
    ``RETRY_DELAYS_S``; then ``FetchError``.
    """
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    problem = ""
    for delay in (0.0, *RETRY_DELAYS_S):
        if delay:
            sleep(delay)
        limiter.wait()
        try:
            with opener(request, timeout=TIMEOUT_S) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as err:
            if err.code not in RETRY_HTTP_CODES:
                try:
                    body = json.loads(err.read())
                except ValueError:
                    raise FetchError(f"HTTP {err.code} from OSRM for {url}") from err
                if isinstance(body, dict) and "code" in body:
                    return body
                raise FetchError(f"HTTP {err.code} from OSRM for {url}") from err
            problem = f"HTTP {err.code}"
        except (urllib.error.URLError, TimeoutError) as err:
            problem = str(err)
    raise FetchError(f"OSRM unreachable after {1 + len(RETRY_DELAYS_S)} tries ({problem}): {url}")


def cache_path(cache_dir: Path, pair_id: str) -> Path:
    return cache_dir / f"{pair_id}.json"


def load_cache(cache_dir: Path, pair_id: str, url: str) -> dict[str, Any] | None:
    """The cached response, or ``None`` if missing or made for another URL (coordinates moved)."""
    path = cache_path(cache_dir, pair_id)
    if not path.exists():
        return None
    entry = json.loads(path.read_text(encoding="utf-8"))
    return entry["response"] if entry.get("url") == url else None


def save_cache(cache_dir: Path, pair_id: str, url: str, response: Mapping[str, Any]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    _write_atomic(cache_path(cache_dir, pair_id), _dumps({"url": url, "response": response}))


# --- parsing --------------------------------------------------------------------------------------
def parse_routes(response: Mapping[str, Any]) -> list[Route]:
    """Routes from an OSRM response, fastest first; none when OSRM reports an error."""
    if response.get("code") != "Ok":
        return []
    routes = []
    for index, raw in enumerate(response.get("routes", [])):
        steps = tuple(
            Step(
                km=step["distance"] / 1000,
                ref=step.get("ref") or None,
                motorway="motorway" in ((step.get("intersections") or [{}])[0].get("classes", [])),
                geometry=tuple(
                    (float(lon), float(lat))
                    for lon, lat in (step.get("geometry") or {}).get("coordinates", [])
                ),
            )
            for leg in raw["legs"]
            for step in leg["steps"]
        )
        geometry = tuple((float(lon), float(lat)) for lon, lat in raw["geometry"]["coordinates"])
        routes.append(Route(index, raw["distance"] / 1000, raw["duration"] / 60, geometry, steps))
    return routes


# --- geometry -------------------------------------------------------------------------------------
def _xy(p: Point) -> Point:
    return (p[0] * _KM_PER_DEG_LON, p[1] * _KM_PER_DEG_LAT)


def _segment_km(p: Point, a: Point, b: Point) -> float:
    """Distance from ``p`` to segment ``ab`` (all in projected km)."""
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    length2 = dx * dx + dy * dy
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / length2))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def _polyline_segments(points: Sequence[Point]) -> list[tuple[Point, Point]]:
    """Projected segments; a single point becomes one zero-length segment."""
    xy = [_xy(p) for p in points]
    if len(xy) == 1:
        return [(xy[0], xy[0])]
    return list(itertools.pairwise(xy))


def _town_segments(route: Route) -> list[tuple[Point, Point]]:
    """Projected segments of the route that are not on a motorway. Falls back to the whole
    route when the response has no per-step geometry."""
    if not route.steps or not all(s.geometry for s in route.steps):
        return _polyline_segments(route.geometry)
    return [seg for s in route.steps if not s.on_motorway for seg in _polyline_segments(s.geometry)]


def via_city(
    route: Route, cities: Mapping[str, Mapping[str, Any]], endpoints: tuple[str, str]
) -> tuple[str, float] | None:
    """The closest other city within ``VIA_CITY_RADIUS_KM`` of the route, with its distance.

    Motorway parts (R6, R7) don't count (author, 2026-12-22, D-037): a motorway that passes a
    town at 1.5 km is a separate road, not a trip through that town.
    """
    segments = _town_segments(route)
    if not segments:
        return None
    xs = [p[0] for seg in segments for p in seg]
    ys = [p[1] for seg in segments for p in seg]
    r = VIA_CITY_RADIUS_KM
    min_x, max_x, min_y, max_y = min(xs) - r, max(xs) + r, min(ys) - r, max(ys) + r
    best: tuple[str, float] | None = None
    for cid in sorted(cities):
        if cid in endpoints:
            continue
        c = _xy((cities[cid]["lon"], cities[cid]["lat"]))
        if not (min_x <= c[0] <= max_x and min_y <= c[1] <= max_y):
            continue
        d = min(_segment_km(c, a, b) for a, b in segments)
        if d <= r and (best is None or d < best[1]):
            best = (cid, d)
    return best


def _segment_key(a: Point, b: Point) -> tuple[Point, Point]:
    pa = (round(a[0], 6), round(a[1], 6))
    pb = (round(b[0], 6), round(b[1], 6))
    return (pa, pb) if pa <= pb else (pb, pa)


def _segment_keys(route: Route) -> set[tuple[Point, Point]]:
    return {_segment_key(a, b) for a, b in itertools.pairwise(route.geometry)}


def overlap(route: Route, other_keys: set[tuple[Point, Point]]) -> float:
    """Share of ``route``'s length on segments that another route also uses.

    Routes in one OSRM response come from the same road graph, so shared road has identical node
    coordinates; matching segments by their endpoints is exact.
    """
    total = shared = 0.0
    for a, b in itertools.pairwise(route.geometry):
        d = math.dist(_xy(a), _xy(b))
        total += d
        if _segment_key(a, b) in other_keys:
            shared += d
    return shared / total if total else 1.0


def simplify(points: Sequence[Point], tolerance_km: float = SIMPLIFY_TOLERANCE_KM) -> list[Point]:
    """Douglas-Peucker (iterative), keeping the original points; first and last always stay."""
    if len(points) <= 2:
        return list(points)
    xy = [_xy(p) for p in points]
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        lo, hi = stack.pop()
        best_i, best_d = -1, tolerance_km
        for i in range(lo + 1, hi):
            d = _segment_km(xy[i], xy[lo], xy[hi])
            if d > best_d:
                best_i, best_d = i, d
        if best_i >= 0:
            keep[best_i] = True
            stack.extend([(lo, best_i), (best_i, hi)])
    return [p for p, k in zip(points, keep, strict=True) if k]


# --- decisions ------------------------------------------------------------------------------------
def select_routes(
    routes: Sequence[Route], cities: Mapping[str, Mapping[str, Any]], endpoints: tuple[str, str]
) -> tuple[list[Decision], bool]:
    """Decide which routes become roads. Returns the decisions and whether the via-city fallback
    was used (every route passes another city, so the fastest is kept anyway, flagged)."""
    decisions: list[Decision] = []
    kept: list[tuple[int, set[tuple[Point, Point]]]] = []  # (road number, segment keys)
    for route in routes:
        via = via_city(route, cities, endpoints)
        if via is not None:
            name = cities[via[0]].get("name", via[0])
            decisions.append(Decision(route, False, f"passes {name} ({via[1]:.1f} km away)"))
            continue
        shares = [(overlap(route, keys), n) for n, keys in kept]
        worst = max(shares, default=None)
        if worst is not None and worst[0] > OVERLAP_MAX:
            decisions.append(Decision(route, False, f"overlaps road -{worst[1]} by {worst[0]:.0%}"))
            continue
        if len(kept) >= MAX_ALTERNATIVES:
            decisions.append(Decision(route, False, f"cap of {MAX_ALTERNATIVES} roads reached"))
            continue
        n = len(kept) + 1
        kept.append((n, _segment_keys(route)))
        reason = (
            "fastest" if n == 1 else f"alternative (max overlap {worst[0] if worst else 0:.0%})"
        )
        decisions.append(Decision(route, True, reason))

    if routes and not kept:
        decisions[0].kept = True
        decisions[0].reason += "; kept anyway, no direct route"
        return decisions, True
    return decisions, False


def normalize_refs(ref: str | None) -> list[str]:
    """``"M-2; E 80"`` -> ``["M2"]``: no spaces or dashes, upper case, European E refs dropped."""
    if not ref:
        return []
    out = []
    for part in ref.split(";"):
        clean = re.sub(r"[\s\-]", "", part).upper()
        if clean and not re.fullmatch(r"E\d+", clean):
            out.append(clean)
    return out


def road_type(route: Route, hint: RoadType) -> tuple[RoadType, str | None, bool]:
    """Type and dominant ref of a route; the bool is True when there were no refs (hint used)."""
    total = sum(s.km for s in route.steps)
    motorway_km = sum(s.km for s in route.steps if s.motorway)
    by_ref: dict[str, float] = {}
    for s in route.steps:
        for ref in normalize_refs(s.ref):
            by_ref[ref] = by_ref.get(ref, 0.0) + s.km
    dominant = max(sorted(by_ref), key=lambda r: by_ref[r], default=None)
    if total > 0 and motorway_km / total >= MOTORWAY_SHARE_MIN:
        return RoadType.HIGHWAY, dominant, False
    if dominant is None:
        return hint, None, True
    if dominant in HIGHWAY_REFS:
        return RoadType.HIGHWAY, dominant, False
    if MAIN_REF.match(dominant):
        return RoadType.MAIN, dominant, False
    return RoadType.REGIONAL, dominant, False


def _placeholder_road(pair: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "id": f"{pair['id']}-1",
        "from": pair["from"],
        "to": pair["to"],
        "km": None,
        "type": pair["type"],
        "base_traffic": pair["base_traffic"],
        "ref": None,
        "source": RoadSource.PLACEHOLDER.value,
    }


def make_pair_result(
    pair: Mapping[str, Any],
    response: Mapping[str, Any],
    cities: Mapping[str, Mapping[str, Any]],
) -> PairResult:
    """Turn one cached OSRM response into the pair's roads, geometry and review notes."""
    a, b = cities[pair["from"]], cities[pair["to"]]
    straight = haversine_km(a["lat"], a["lon"], b["lat"], b["lon"])
    routes = parse_routes(response)
    decisions, fallback = select_routes(routes, cities, (pair["from"], pair["to"]))
    result = PairResult(pair, straight, decisions, [], {})
    if not any(d.kept for d in decisions):
        result.roads.append(_placeholder_road(pair))
        result.note = f"no OSRM route (code {response.get('code')!r}); kept the placeholder road"
        return result

    hint = RoadType(pair["type"])
    for n, decision in enumerate((d for d in decisions if d.kept), start=1):
        route = decision.route
        road_id = f"{pair['id']}-{n}"
        decision.road_id = road_id
        flags = result.flags.setdefault(road_id, [])
        km = round(route.km, 1)
        if km < straight:
            km = math.ceil(straight * 10) / 10
            flags.append(f"OSRM km {route.km:.2f} < straight line {straight:.2f}; raised to {km}")
        rtype, ref, no_refs = road_type(route, hint)
        if no_refs:
            flags.append(f"no road refs; kept the spec type {hint.value}")
        elif rtype is not hint:
            flags.append(f"type {rtype.value} differs from the spec hint {hint.value}")
        if fallback:
            flags.append("passes another city; not directly connected (O-07)")
        if n > 1:
            flags.append("alternative: set its base_traffic in road_overrides.json (D-024)")
        result.roads.append(
            {
                "id": road_id,
                "from": pair["from"],
                "to": pair["to"],
                "km": km,
                "type": rtype.value,
                "base_traffic": pair["base_traffic"],
                "ref": ref,
                "source": RoadSource.OSRM.value,
            }
        )
        result.geometry[road_id] = [
            [round(lon, 5), round(lat, 5)] for lon, lat in simplify(route.geometry)
        ]
    return result


# --- author overrides -----------------------------------------------------------------------------
OVERRIDE_FIELDS = frozenset({"base_traffic", "type", "km", "drop"})


def apply_overrides(
    results: Sequence[PairResult], overrides: Mapping[str, Mapping[str, Any]]
) -> None:
    """Apply ``road_overrides.json`` in place. Bad ids, fields or values raise ``ValueError``."""
    by_id = {road["id"]: (res, road) for res in results for road in res.roads}
    for road_id in sorted(overrides):
        if road_id not in by_id:
            raise ValueError(f"road_overrides.json: unknown road id {road_id!r}")
        changes = overrides[road_id]
        unknown = sorted(set(changes) - OVERRIDE_FIELDS)
        if unknown:
            raise ValueError(f"road_overrides.json: {road_id}: unknown field(s) {unknown}")
        res, road = by_id[road_id]
        flags = res.flags.setdefault(road_id, [])
        if changes.get("drop"):
            if len(res.roads) == 1:
                raise ValueError(f"road_overrides.json: {road_id} is the only road of its pair")
            res.roads.remove(road)
            res.geometry.pop(road_id, None)
            flags.append("dropped by road_overrides.json")
            continue
        if "type" in changes:
            road["type"] = RoadType(changes["type"]).value
        if "base_traffic" in changes:
            road["base_traffic"] = TrafficLevel(changes["base_traffic"]).value
        if "km" in changes:
            road["km"] = float(changes["km"])
            road["source"] = RoadSource.MANUAL.value
        flags[:] = [f for f in flags if not f.startswith("alternative: set")]
        flags.append(
            "overridden: " + ", ".join(f"{k}={changes[k]}" for k in sorted(changes) if k != "drop")
        )


# --- review ---------------------------------------------------------------------------------------
def _maps_link(a: Mapping[str, Any], b: Mapping[str, Any]) -> str:
    return f"https://www.google.com/maps/dir/{a['lat']},{a['lon']}/{b['lat']},{b['lon']}"


def render_review(results: Sequence[PairResult], cities: Mapping[str, Mapping[str, Any]]) -> str:
    roads = [r for res in results for r in res.roads]
    alternatives = sum(max(len(res.roads) - 1, 0) for res in results)
    placeholders = [r["id"] for r in roads if r["source"] == RoadSource.PLACEHOLDER.value]
    flagged = [res for res in results if res.note or any(res.flags.values())]
    lines = [
        "# Road review",
        "",
        "_Generated by `tools/fetch_roads.py` from the OSRM cache (`data/raw/osrm/`). "
        "Do not edit: put changes in `data/road_overrides.json` and rerun the tool._",
        "",
        f"Rules: a route within {VIA_CITY_RADIUS_KM} km of another city is dropped; an alternative "
        f"is kept only if it shares at most {OVERLAP_MAX:.0%} of its length with each kept road; "
        f"at most {MAX_ALTERNATIVES} roads per pair (D-022, D-035). OSRM minutes are shown for "
        "reference only; the app uses its own speed and traffic model.",
        "",
        "## Summary",
        "",
        f"- Pairs: {len(results)}",
        f"- Roads written: {len(roads)} ({alternatives} alternatives)",
        f"- Placeholders left: {len(placeholders)}"
        + (f" ({', '.join(placeholders)})" if placeholders else ""),
        f"- Pairs with flags: {len(flagged)}",
        "",
        "## Author checklist",
        "",
        "- [ ] Spot-check a few km values with the Google Maps links below.",
        "- [ ] Set `base_traffic` for every alternative road in `road_overrides.json` (D-024).",
        "- [ ] Decide the pairs flagged as not directly connected (O-07).",
        "",
        "## Pairs",
    ]
    for res in results:
        a, b = cities[res.pair["from"]], cities[res.pair["to"]]
        if lines[-1]:
            lines.append("")
        lines += [
            f"### {a.get('name', res.pair['from'])} – {b.get('name', res.pair['to'])} "
            f"(`{res.pair['id']}`)",
            "",
            f"Straight line {res.straight_km:.1f} km · spec hint: {res.pair['type']}, "
            f"{res.pair['base_traffic']} · [Google Maps]({_maps_link(a, b)})",
            "",
        ]
        if res.note:
            lines += [f"**{res.note}**", ""]
        if res.decisions:
            lines += ["| OSRM route | km | OSRM min | refs | result |", "| - | - | - | - | - |"]
            roads_by_id = {r["id"]: r for r in res.roads}
            for d in res.decisions:
                refs = ", ".join(
                    dict.fromkeys(x for s in d.route.steps for x in normalize_refs(s.ref))
                )
                if d.kept and d.road_id in roads_by_id:
                    road = roads_by_id[d.road_id]
                    outcome = (
                        f"kept → `{d.road_id}` ({road['km']} km, {road['type']}, "
                        f"{road['base_traffic']}): {d.reason}"
                    )
                elif d.kept:
                    outcome = f"kept as `{d.road_id}`, then dropped by road_overrides.json"
                else:
                    outcome = f"dropped: {d.reason}"
                lines.append(
                    f"| {d.route.index + 1} | {d.route.km:.1f} | {d.route.minutes:.1f} | "
                    f"{refs or '–'} | {outcome} |"
                )
            lines.append("")
        for road_id, flags in res.flags.items():
            lines += [f"- `{road_id}`: {flag}" for flag in flags]
        if any(res.flags.values()):
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# --- files ----------------------------------------------------------------------------------------
def _dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def _write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build(
    data_dir: Path, responses: Mapping[str, Mapping[str, Any]]
) -> tuple[list[dict[str, Any]], dict[str, list[list[float]]], str]:
    """Roads, geometry and review text from cached responses; validated by ``build_network``."""
    city_list = _read_json(data_dir / "cities.json")
    cities = {c["id"]: c for c in city_list}
    pairs = _read_json(data_dir / "road_pairs.json")
    results = [make_pair_result(p, responses[p["id"]], cities) for p in pairs]
    overrides_path = data_dir / "road_overrides.json"
    if overrides_path.exists():
        apply_overrides(results, _read_json(overrides_path))
    roads = [r for res in results for r in res.roads]
    build_network(city_list, roads)  # the app's loader must accept the output
    geometry = {rid: pts for res in results for rid, pts in res.geometry.items()}
    return roads, geometry, render_review(results, cities)


def main(
    argv: Sequence[str] | None = None,
    *,
    opener: Opener = urllib.request.urlopen,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--fetch", action="store_true", help="fetch pairs missing from the cache")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR, help="default: project data/")
    args = parser.parse_args(argv)
    data_dir: Path = args.data_dir
    cache_dir = data_dir / "raw" / "osrm"

    cities = {c["id"]: c for c in _read_json(data_dir / "cities.json")}
    pairs = _read_json(data_dir / "road_pairs.json")
    urls = {p["id"]: build_url(cities[p["from"]], cities[p["to"]]) for p in pairs}
    responses = {pid: load_cache(cache_dir, pid, url) for pid, url in urls.items()}
    missing = [pid for pid, resp in responses.items() if resp is None]

    if missing and not args.fetch:
        print(
            f"{len(missing)} of {len(pairs)} pairs missing from the cache; "
            f"run with --fetch to get them from OSRM: {', '.join(missing)}",
            file=sys.stderr,
        )
        return 1
    if missing:
        limiter = RateLimiter(REQUEST_INTERVAL_S, clock, sleep)
        for i, pid in enumerate(missing, start=1):
            print(f"[{i}/{len(missing)}] {pid}", file=sys.stderr)
            try:
                response = fetch(urls[pid], limiter=limiter, opener=opener, sleep=sleep)
            except FetchError as err:
                print(f"error: {err}; the {i - 1} pairs fetched so far are cached", file=sys.stderr)
                return 2
            save_cache(cache_dir, pid, urls[pid], response)
            responses[pid] = response

    roads, geometry, review = build(data_dir, {k: v for k, v in responses.items() if v is not None})
    _write_atomic(data_dir / "roads.json", _dumps(roads))
    _write_atomic(data_dir / "road_geometry.json", _dumps(geometry))
    _write_atomic(data_dir / "roads_review.md", review)
    osrm = sum(r["source"] == RoadSource.OSRM.value for r in roads)
    review_path = data_dir / "roads_review.md"
    print(f"wrote {len(roads)} roads ({osrm} from OSRM); see {review_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
