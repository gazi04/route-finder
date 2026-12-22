"""Tests for the shared algorithm helpers and the result model."""

import math

import pytest

from kosovo_route_finder.algorithms._common import (
    ExpansionCounter,
    MemoryMeter,
    Stopwatch,
    Tracer,
    backtrack_note,
    build_result,
    check_endpoints,
    expand_note,
    goal_note,
    path_metrics,
    reconstruct_path,
    values_text,
)
from kosovo_route_finder.enums import CostMode, Event, Scenario, Status
from kosovo_route_finder.graph import RoadNetwork, SearchGraph, make_view
from kosovo_route_finder.result import SearchResult


@pytest.fixture(scope="module")
def view(network: RoadNetwork) -> SearchGraph:
    return make_view(network, CostMode.TIME, Scenario.NORMAL)


# --- counters ------------------------------------------------------------------


def test_expansion_counter_counts_repeats() -> None:
    c = ExpansionCounter()
    assert c.expand("a") is True
    assert c.expand("b") is True
    assert c.expand("a") is False
    assert (c.total, c.unique) == (3, 2)
    assert c.order == ("a", "b")


def test_memory_meter_keeps_peak() -> None:
    m = MemoryMeter()
    for size in (1, 4, 2, 3):
        m.observe(size)
    assert m.peak == 4


def test_stopwatch_measures_non_negative_time() -> None:
    assert Stopwatch().elapsed_ms() >= 0.0


# --- tracer --------------------------------------------------------------------


def test_tracer_records_numbered_steps(view: SearchGraph) -> None:
    t = Tracer(view)
    t.add(Event.EXPAND, "prishtine", ["ferizaj"], ["prishtine"], "n1", h=1.0)
    t.add(Event.GOAL, "ferizaj", [], ["prishtine"], "n2")
    assert [s.step for s in t.steps] == [1, 2]
    assert t.steps[0].frontier == ("ferizaj",)
    assert t.steps[0].h == 1.0
    assert t.steps[0].f is None
    assert not t.truncated


def test_disabled_tracer_records_nothing(view: SearchGraph) -> None:
    t = Tracer(view, record=False)
    assert not t.enabled
    t.add(Event.EXPAND, "prishtine", [], [], "x")
    assert t.steps == []
    assert not t.truncated


def test_tracer_cap_truncates(view: SearchGraph) -> None:
    t = Tracer(view, max_steps=2)
    for _ in range(2):
        t.add(Event.EXPAND, "prishtine", [], [], "x")
    assert len(t.steps) == 2
    assert not t.truncated  # exactly at the cap: nothing lost yet
    assert t.enabled  # so the next step is still offered, which marks the truncation
    t.add(Event.EXPAND, "prishtine", [], [], "x")
    assert len(t.steps) == 2
    assert t.truncated
    assert not t.enabled


def test_tracer_names_use_diacritics(view: SearchGraph) -> None:
    assert Tracer(view).name("kacanik") == "Kaçanik"


# --- notes ---------------------------------------------------------------------


def test_notes() -> None:
    assert expand_note("Ferizaj", h=32.44) == "Expand Ferizaj (h=32.4)"
    assert expand_note("Ferizaj") == "Expand Ferizaj"
    assert values_text(g=1, h=2, f=3) == "g=1.0, h=2.0, f=3.0"
    assert goal_note("Prizren", 61.27) == "Goal reached: Prizren (cost 61.3)"
    assert (
        backtrack_note("Ferizaj", 51.2, 48.0)
        == "Backtrack from Ferizaj: best f=51.2 > f_limit=48.0"
    )
    assert backtrack_note("Pejë", math.inf, 10) == "Backtrack from Pejë: best f=∞ > f_limit=10.0"


# --- paths ---------------------------------------------------------------------


def test_reconstruct_path() -> None:
    parents: dict[str, str | None] = {"a": None, "b": "a", "c": "b"}
    assert reconstruct_path(parents, "c") == ["a", "b", "c"]
    assert reconstruct_path(parents, "a") == ["a"]


def test_path_metrics_sums_edges(view: SearchGraph) -> None:
    path = ["prishtine", "ferizaj", "kacanik"]
    cost, km, minutes, roads = path_metrics(view, path)
    assert km == pytest.approx(view.km(*path[:2]) + view.km(*path[1:]))
    assert minutes == pytest.approx(view.minutes(*path[:2]) + view.minutes(*path[1:]))
    assert cost == pytest.approx(minutes)  # time mode
    assert roads == ["prishtine-ferizaj-1", "ferizaj-kacanik-1"]


def test_path_metrics_single_city(view: SearchGraph) -> None:
    assert path_metrics(view, ["prishtine"]) == (0.0, 0.0, 0.0, [])


def test_check_endpoints(view: SearchGraph) -> None:
    check_endpoints(view, "prishtine", "prizren")
    with pytest.raises(ValueError, match="unknown start"):
        check_endpoints(view, "atlantis", "prizren")
    with pytest.raises(ValueError, match="unknown goal"):
        check_endpoints(view, "prishtine", "atlantis")


# --- results -------------------------------------------------------------------


def _result(view: SearchGraph, path: list[str] | None, status: Status) -> SearchResult:
    counter = ExpansionCounter()
    for node in ("prishtine", "ferizaj", "prishtine"):
        counter.expand(node)
    memory = MemoryMeter()
    memory.observe(5)
    tracer = Tracer(view)
    tracer.add(Event.EXPAND, "prishtine", [], [], "x")
    return build_result(
        algorithm="TEST",
        graph=view,
        start="prishtine",
        goal="kacanik",
        path=path,
        status=status,
        counter=counter,
        memory=memory,
        runtime_ms=1.5,
        tracer=tracer,
    )


def test_found_result(view: SearchGraph) -> None:
    r = _result(view, ["prishtine", "ferizaj", "kacanik"], Status.FOUND)
    assert r.found
    assert r.path_edges == 2
    assert r.path_roads == ("prishtine-ferizaj-1", "ferizaj-kacanik-1")
    assert (r.nodes_expanded, r.unique_nodes_expanded, r.re_expansions) == (3, 2, 1)
    assert r.max_memory == 5
    assert (r.mode, r.scenario) == (CostMode.TIME, Scenario.NORMAL)
    assert len(r.trace) == 1


def test_not_found_result(view: SearchGraph) -> None:
    r = _result(view, None, Status.NO_PATH)
    assert not r.found
    assert r.path == ()
    assert r.path_roads == ()
    assert r.path_edges == 0
    assert math.isinf(r.path_cost)
    assert math.isinf(r.path_km)
    assert math.isinf(r.path_minutes)


@pytest.mark.parametrize(
    ("path", "status"),
    [(None, Status.FOUND), (["prishtine"], Status.NO_PATH), (["prishtine"], Status.LIMIT)],
)
def test_path_status_mismatch_rejected(
    view: SearchGraph, path: list[str] | None, status: Status
) -> None:
    with pytest.raises(ValueError, match="mismatch"):
        _result(view, path, status)


def test_to_row_is_flat(view: SearchGraph) -> None:
    row = _result(view, ["prishtine", "ferizaj", "kacanik"], Status.FOUND).to_row()
    assert row["path"] == "prishtine > ferizaj > kacanik"
    assert row["mode"] == "time"
    assert row["status"] == "found"
    assert row["re_expansions"] == 1
    assert row["trace_steps"] == 1
    assert all(isinstance(v, str | int | float | bool) for v in row.values())


def test_results_are_immutable(view: SearchGraph) -> None:
    r = _result(view, ["prishtine", "ferizaj", "kacanik"], Status.FOUND)
    with pytest.raises(AttributeError):
        r.path_cost = 0.0  # type: ignore[misc]
