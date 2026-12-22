"""The one-time OSRM tool (step 2b). Everything runs offline, on responses from ``osrm_samples``."""

import io
import json
import math
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from typing import Any

import pytest

import fetch_roads as fr
from kosovo_route_finder.enums import RoadType
from kosovo_route_finder.geo import haversine_km
from kosovo_route_finder.graph import build_network
from osrm_samples import (
    DETOUR,
    FAR,
    FAR_SOUTH,
    MID,
    NO_ROUTE,
    NORTH,
    SOUTH,
    STRAIGHT,
    A,
    B,
    response,
    route,
)

CITIES = {c["id"]: c for c in (A, B, FAR)}
URL = fr.build_url(A, B)
PAIR = {"id": "a-b", "from": "a", "to": "b", "type": "main", "base_traffic": "medium"}


def _routes(*raw: dict[str, Any]) -> list[fr.Route]:
    return fr.parse_routes(response(*raw))


def _result(resp: dict[str, Any], cities: dict[str, Any] | None = None) -> fr.PairResult:
    return fr.make_pair_result(PAIR, resp, cities or CITIES)


# --- requests and cache ---------------------------------------------------------------------------
def test_url_is_lon_lat_with_the_planned_query() -> None:
    assert fr.build_url(A, B) == (
        "https://router.project-osrm.org/route/v1/driving/21.0,42.0;21.2,42.0"
        "?alternatives=3&steps=true&overview=full&geometries=geojson"
    )


def test_cache_round_trip_and_stale_url(tmp_path: Path) -> None:
    resp = response(route(STRAIGHT))
    assert fr.load_cache(tmp_path, "a-b", "u1") is None
    fr.save_cache(tmp_path / "raw", "a-b", "u1", resp)
    assert fr.load_cache(tmp_path / "raw", "a-b", "u1") == resp
    assert fr.load_cache(tmp_path / "raw", "a-b", "u2") is None, "coordinates moved"


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _http_error(code: int, body: bytes = b"") -> urllib.error.HTTPError:
    return urllib.error.HTTPError(URL, code, "error", Message(), io.BytesIO(body))


class FakeOpener:
    """Stands in for ``urllib.request.urlopen``: answers by URL, or from a queue of outcomes
    (a response dict, or an exception to raise). Counts the calls."""

    def __init__(self, *outcomes: Any, by_url: dict[str, Any] | None = None) -> None:
        self.queue = list(outcomes)
        self.by_url = by_url or {}
        self.calls = 0

    def __call__(self, request: urllib.request.Request, *, timeout: float) -> io.BytesIO:
        assert request.get_header("User-agent") == fr.USER_AGENT
        assert timeout == fr.TIMEOUT_S
        self.calls += 1
        item = self.by_url[request.full_url] if self.by_url else self.queue.pop(0)
        if isinstance(item, BaseException):
            raise item
        return io.BytesIO(json.dumps(item).encode())


def test_fetch_retries_then_succeeds() -> None:
    clock = FakeClock()
    ok = response(route(STRAIGHT))
    opener = FakeOpener(_http_error(503), urllib.error.URLError("down"), ok)
    limiter = fr.RateLimiter(fr.REQUEST_INTERVAL_S, clock, clock.sleep)
    assert fr.fetch(URL, limiter=limiter, opener=opener, sleep=clock.sleep) == ok
    assert opener.calls == 3
    assert clock.sleeps == [2.0, 4.0], "backoff waits already cover the 1 s rate limit"


def test_fetch_gives_up_after_all_retries() -> None:
    clock = FakeClock()
    opener = FakeOpener(*[_http_error(429)] * 4)
    limiter = fr.RateLimiter(fr.REQUEST_INTERVAL_S, clock, clock.sleep)
    with pytest.raises(fr.FetchError, match="4 tries"):
        fr.fetch(URL, limiter=limiter, opener=opener, sleep=clock.sleep)
    assert opener.calls == 4


def test_fetch_returns_osrm_errors_without_retrying() -> None:
    clock = FakeClock()
    opener = FakeOpener(_http_error(400, json.dumps(NO_ROUTE).encode()))
    limiter = fr.RateLimiter(fr.REQUEST_INTERVAL_S, clock, clock.sleep)
    assert fr.fetch(URL, limiter=limiter, opener=opener, sleep=clock.sleep) == NO_ROUTE
    assert opener.calls == 1


@pytest.mark.parametrize("body", [b"not json", b"[1, 2]"])
def test_fetch_fails_on_unexpected_client_error(body: bytes) -> None:
    clock = FakeClock()
    limiter = fr.RateLimiter(fr.REQUEST_INTERVAL_S, clock, clock.sleep)
    with pytest.raises(fr.FetchError, match="HTTP 404"):
        fr.fetch(URL, limiter=limiter, opener=FakeOpener(_http_error(404, body)), sleep=clock.sleep)


def test_rate_limiter_spaces_requests() -> None:
    clock = FakeClock()
    limiter = fr.RateLimiter(1.0, clock, clock.sleep)
    limiter.wait()
    clock.now += 0.25
    limiter.wait()
    clock.now += 3.0
    limiter.wait()
    assert clock.sleeps == [pytest.approx(0.75)]


# --- filters --------------------------------------------------------------------------------------
def test_parse_routes() -> None:
    [r] = _routes(route(STRAIGHT, refs=[("M-2;E80", 0.75), (None, 0.25)], km=17.0, minutes=15.0))
    assert (r.index, r.km, r.minutes) == (0, 17.0, 15.0)
    assert r.geometry[0] == (21.0, 42.0)
    assert [s.ref for s in r.steps] == ["M-2;E80", None]
    assert fr.parse_routes(NO_ROUTE) == []


def test_via_city_finds_a_city_next_to_a_long_segment() -> None:
    """No vertex is near Midway, but the segment passes 0.55 km from it."""
    [r] = _routes(route([STRAIGHT[0], STRAIGHT[-1]]))
    hit = fr.via_city(r, {**CITIES, "mid": MID}, ("a", "b"))
    assert hit is not None
    assert hit[0] == "mid"
    assert hit[1] == pytest.approx(0.55, abs=0.01)
    assert fr.via_city(r, CITIES, ("a", "b")) is None, "endpoints are not 'other' cities"
    empty = fr.Route(0, 1.0, 1.0, (), ())
    assert fr.via_city(empty, {**CITIES, "mid": MID}, ("a", "b")) is None


def _three_steps(middle_ref: str) -> fr.Route:
    """STRAIGHT in 3 steps; only the middle one (21.04-21.16) comes near Midway."""
    [r] = _routes(
        route(
            STRAIGHT,
            refs=[("M2", 0.2), (middle_ref, 0.6), ("M2", 0.2)],
            step_coords=[STRAIGHT[:3], STRAIGHT[2:9], STRAIGHT[8:]],
        )
    )
    return r


def test_motorway_passing_a_town_is_not_via_city() -> None:
    """D-037: R6/R7 skirt towns, so their parts don't count; ordinary roads still do."""
    cities = {**CITIES, "mid": MID}
    assert fr.via_city(_three_steps("R 6"), cities, ("a", "b")) is None
    hit = fr.via_city(_three_steps("M2"), cities, ("a", "b"))
    assert hit is not None
    assert hit[0] == "mid"


def test_route_entirely_on_motorway_is_never_via_city() -> None:
    [r] = _routes(route(STRAIGHT, refs=[("R7", 1.0)], step_coords=[STRAIGHT]))
    assert fr.via_city(r, {**CITIES, "mid": MID}, ("a", "b")) is None
    [r] = _routes(route(STRAIGHT, refs=[(None, 1.0)], motorway=True, step_coords=[STRAIGHT]))
    assert r.steps[0].on_motorway
    assert fr.via_city(r, {**CITIES, "mid": MID}, ("a", "b")) is None


def test_overlap() -> None:
    straight, detour, south = _routes(route(STRAIGHT), route(DETOUR), route(SOUTH))
    keys = fr._segment_keys(straight)
    assert fr.overlap(straight, keys) == pytest.approx(1.0)
    assert fr.overlap(detour, keys) == pytest.approx(0.8, abs=0.01)
    assert fr.overlap(south, keys) == 0.0


def test_select_drops_near_copies_and_keeps_distinct_roads() -> None:
    routes = _routes(route(STRAIGHT), route(DETOUR), route(SOUTH), route(NORTH), route(FAR_SOUTH))
    decisions, fallback = fr.select_routes(routes, CITIES, ("a", "b"))
    assert not fallback
    assert [d.kept for d in decisions] == [True, False, True, True, False]
    assert decisions[1].reason == "overlaps road -1 by 80%"
    assert decisions[4].reason == "cap of 3 roads reached"


def test_select_drops_routes_through_another_city() -> None:
    routes = _routes(route(STRAIGHT), route(SOUTH))
    decisions, fallback = fr.select_routes(routes, {**CITIES, "mid": MID}, ("a", "b"))
    assert not fallback
    assert [d.kept for d in decisions] == [False, True]
    assert decisions[0].reason == "passes Midway (0.6 km away)"


def test_select_keeps_the_fastest_when_every_route_passes_a_city() -> None:
    routes = _routes(route(STRAIGHT), route(DETOUR))
    decisions, fallback = fr.select_routes(routes, {**CITIES, "mid": MID}, ("a", "b"))
    assert fallback
    assert [d.kept for d in decisions] == [True, False]
    assert decisions[0].reason.endswith("kept anyway, no direct route")


# --- road type ------------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("refs", "motorway", "expected", "ref"),
    [
        ([("R6", 0.9), (None, 0.1)], False, RoadType.HIGHWAY, "R6"),
        ([("R 7", 1.0)], False, RoadType.HIGHWAY, "R7"),
        ([(None, 1.0)], True, RoadType.HIGHWAY, None),
        ([("M-2;E80", 0.8), ("R101", 0.2)], False, RoadType.MAIN, "M2"),
        ([("N9", 1.0)], False, RoadType.MAIN, "N9"),
        ([("R101", 0.6), ("M2", 0.4)], False, RoadType.REGIONAL, "R101"),
        ([("E65", 1.0)], False, RoadType.REGIONAL, None),  # only an E ref: treated as no ref
    ],
    ids=["R6", "R7-spaced", "motorway-class", "M-with-E", "N", "R101", "E-only"],
)
def test_road_type(
    refs: list[tuple[str | None, float]], motorway: bool, expected: RoadType, ref: str | None
) -> None:
    [r] = _routes(route(STRAIGHT, refs=refs, motorway=motorway))
    hint = RoadType.REGIONAL
    rtype, dominant, no_refs = fr.road_type(r, hint)
    assert (rtype, dominant) == (expected, ref)
    assert no_refs == (ref is None and not motorway)


def test_no_refs_keep_the_spec_type_and_are_flagged() -> None:
    res = _result(response(route(STRAIGHT, refs=[(None, 1.0)])))
    assert res.roads[0]["type"] == "main"
    assert res.flags["a-b-1"] == ["no road refs; kept the spec type main"]


# --- pair results ---------------------------------------------------------------------------------
def test_pair_result_builds_roads_in_the_loader_schema() -> None:
    res = _result(response(route(STRAIGHT, refs=[("R6", 1.0)], km=17.04), route(SOUTH)))
    assert [r["id"] for r in res.roads] == ["a-b-1", "a-b-2"]
    first = res.roads[0]
    assert first == {
        "id": "a-b-1",
        "from": "a",
        "to": "b",
        "km": 17.0,
        "type": "highway",
        "base_traffic": "medium",
        "ref": "R6",
        "source": "osrm",
    }
    assert res.flags["a-b-1"] == ["type highway differs from the spec hint main"]
    assert any("D-024" in f for f in res.flags["a-b-2"])
    assert res.geometry["a-b-1"] == [[21.0, 42.0], [21.2, 42.0]], "straight line simplified"
    build_network(CITIES.values(), res.roads)


def test_km_shorter_than_the_straight_line_is_raised() -> None:
    res = _result(response(route(STRAIGHT, km=10.0)))
    straight = haversine_km(A["lat"], A["lon"], B["lat"], B["lon"])
    assert res.roads[0]["km"] == math.ceil(straight * 10) / 10
    assert res.flags["a-b-1"][0].startswith("OSRM km 10.00 < straight line")
    build_network(CITIES.values(), res.roads)


def test_no_route_keeps_the_placeholder() -> None:
    res = _result(NO_ROUTE)
    assert res.roads == [fr._placeholder_road(PAIR)]
    assert res.roads[0]["km"] is None
    assert res.note is not None
    assert "NoRoute" in res.note


def test_fallback_road_is_flagged() -> None:
    res = _result(response(route(STRAIGHT)), {**CITIES, "mid": MID})
    assert res.flags["a-b-1"][-1] == "passes another city; not directly connected (O-07)"


def test_simplify_keeps_corners_and_ends() -> None:
    assert fr.simplify(STRAIGHT) == [STRAIGHT[0], STRAIGHT[-1]]
    assert fr.simplify(SOUTH) == SOUTH
    assert fr.simplify(SOUTH[:2]) == SOUTH[:2]


# --- overrides ------------------------------------------------------------------------------------
def _two_roads() -> list[fr.PairResult]:
    return [_result(response(route(STRAIGHT), route(SOUTH)))]


def test_overrides_are_applied() -> None:
    results = _two_roads()
    fr.apply_overrides(results, {"a-b-2": {"base_traffic": "high", "type": "regional", "km": 30.0}})
    road = results[0].roads[1]
    assert (road["base_traffic"], road["type"], road["km"], road["source"]) == (
        "high",
        "regional",
        30.0,
        "manual",
    )
    assert results[0].flags["a-b-2"] == ["overridden: base_traffic=high, km=30.0, type=regional"]


def test_override_drop() -> None:
    results = _two_roads()
    fr.apply_overrides(results, {"a-b-2": {"drop": True}})
    assert [r["id"] for r in results[0].roads] == ["a-b-1"]
    assert "a-b-2" not in results[0].geometry


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"a-b-9": {"type": "main"}}, "unknown road id"),
        ({"a-b-1": {"speed": 90}}, "unknown field"),
        ({"a-b-1": {"type": "motorway"}}, "motorway"),
    ],
    ids=["id", "field", "value"],
)
def test_bad_overrides_raise(overrides: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        fr.apply_overrides(_two_roads(), overrides)


def test_override_cannot_drop_the_last_road() -> None:
    results = [_result(response(route(STRAIGHT)))]
    with pytest.raises(ValueError, match="only road"):
        fr.apply_overrides(results, {"a-b-1": {"drop": True}})


# --- main -----------------------------------------------------------------------------------------
PAIRS = [
    PAIR,
    {"id": "b-far", "from": "b", "to": "far", "type": "regional", "base_traffic": "low"},
]
OUTPUTS = ("roads.json", "road_geometry.json", "roads_review.md")


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    (tmp_path / "cities.json").write_text(json.dumps(list(CITIES.values())), encoding="utf-8")
    (tmp_path / "road_pairs.json").write_text(json.dumps(PAIRS), encoding="utf-8")
    return tmp_path


def _server() -> FakeOpener:
    """a-b has three OSRM routes (one a near copy), b-far has no route."""
    return FakeOpener(
        by_url={
            fr.build_url(A, B): response(
                route(STRAIGHT, refs=[("M2", 1.0)]), route(DETOUR), route(SOUTH)
            ),
            fr.build_url(B, FAR): NO_ROUTE,
        }
    )


def test_offline_run_without_cache_writes_nothing(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    def no_network(*_: Any, **__: Any) -> Any:
        raise AssertionError("went online")

    assert fr.main(["--data-dir", str(data_dir)], opener=no_network) == 1
    assert "2 of 2 pairs missing from the cache; run with --fetch" in capsys.readouterr().err
    assert not any((data_dir / name).exists() for name in OUTPUTS)


def test_fetch_then_offline_rebuild(data_dir: Path) -> None:
    clock = FakeClock()
    server = _server()
    args = ["--data-dir", str(data_dir)]
    assert fr.main([*args, "--fetch"], opener=server, sleep=clock.sleep, clock=clock) == 0
    assert server.calls == 2
    assert clock.sleeps == [1.0], "1 request per second"
    first = {name: (data_dir / name).read_text(encoding="utf-8") for name in OUTPUTS}

    roads = json.loads(first["roads.json"])
    assert [(r["id"], r["source"]) for r in roads] == [
        ("a-b-1", "osrm"),
        ("a-b-2", "osrm"),
        ("b-far-1", "placeholder"),
    ]
    build_network(CITIES.values(), roads)
    assert set(json.loads(first["road_geometry.json"])) == {"a-b-1", "a-b-2"}
    review = first["roads_review.md"]
    assert "- Roads written: 3 (1 alternatives)" in review
    assert "dropped: overlaps road -1 by 80%" in review
    assert "**no OSRM route (code 'NoRoute'); kept the placeholder road**" in review
    assert "https://www.google.com/maps/dir/42.0,21.0/42.0,21.2" in review

    # A second run uses the cache only and gives byte-identical files.
    assert fr.main(args, opener=FakeOpener(), clock=clock) == 0
    assert {name: (data_dir / name).read_text(encoding="utf-8") for name in OUTPUTS} == first


def test_overrides_survive_a_rebuild(data_dir: Path) -> None:
    clock = FakeClock()
    args = ["--data-dir", str(data_dir)]
    assert fr.main([*args, "--fetch"], opener=_server(), sleep=clock.sleep, clock=clock) == 0
    overrides = {"a-b-2": {"base_traffic": "high"}, "b-far-1": {"km": 40.0}}
    (data_dir / "road_overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
    assert fr.main(args, opener=FakeOpener(), clock=clock) == 0
    roads = {r["id"]: r for r in json.loads((data_dir / "roads.json").read_text(encoding="utf-8"))}
    assert roads["a-b-2"]["base_traffic"] == "high"
    assert (roads["b-far-1"]["km"], roads["b-far-1"]["source"]) == (40.0, "manual")
    assert "overridden: base_traffic=high" in (data_dir / "roads_review.md").read_text(
        encoding="utf-8"
    )


def test_dropped_road_shows_in_review(data_dir: Path) -> None:
    clock = FakeClock()
    args = ["--data-dir", str(data_dir)]
    assert fr.main([*args, "--fetch"], opener=_server(), sleep=clock.sleep, clock=clock) == 0
    (data_dir / "road_overrides.json").write_text(
        json.dumps({"a-b-2": {"drop": True}}), encoding="utf-8"
    )
    assert fr.main(args, opener=FakeOpener(), clock=clock) == 0
    review = (data_dir / "roads_review.md").read_text(encoding="utf-8")
    assert "kept as `a-b-2`, then dropped by road_overrides.json" in review


def test_fetch_error_stops_but_keeps_the_cache(
    data_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    clock = FakeClock()
    ok = response(route(STRAIGHT))
    opener = FakeOpener(ok, *[_http_error(503)] * 4)
    assert (
        fr.main(
            ["--data-dir", str(data_dir), "--fetch"], opener=opener, sleep=clock.sleep, clock=clock
        )
        == 2
    )
    assert "the 1 pairs fetched so far are cached" in capsys.readouterr().err
    assert fr.load_cache(data_dir / "raw" / "osrm", "a-b", fr.build_url(A, B)) == ok
    assert not (data_dir / "roads.json").exists()


def test_single_point_step_becomes_one_zero_length_segment() -> None:
    """OSRM's last ("arrive") step can be a single point."""
    [(a, b)] = fr._polyline_segments([(21.0, 42.0)])
    assert a == b
    assert fr._polyline_segments([]) == []
