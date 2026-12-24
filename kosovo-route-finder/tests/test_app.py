"""End-to-end smoke tests of the Streamlit page, driven by ``streamlit.testing.v1.AppTest``.

The figure and the text are unit-tested in ``test_viz`` / ``test_display``; these tests check
the wiring: inputs, the Search flow (D-040), messages and the result cards.
"""

import json
from pathlib import Path
from typing import Any

import pytest
from streamlit.testing.v1 import AppTest

from kosovo_route_finder.compare import comparison_rows, explain_all, explain_one
from kosovo_route_finder.config import MAX_TRACE_STEPS
from kosovo_route_finder.display import ALGORITHM_ORDER, ALL, metric_values, step_text
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.result import SearchResult
from kosovo_route_finder.search import run_all, run_search

APP = Path(__file__).resolve().parents[1] / "app.py"
INPUT_KEYS = ("start", "goal", "algorithm", "mode", "scenario", "closed", "search")


@pytest.fixture
def at() -> AppTest:
    app = AppTest.from_file(str(APP), default_timeout=30)
    app.run()
    assert not app.exception
    return app


def _pair_roads(network: RoadNetwork, a: str, b: str) -> list[str]:
    """Every road between two cities; ids come from the data, never hard-coded (D-036)."""
    return sorted(road.id for road in network.roads_by_pair[frozenset((a, b))])


def _search(
    at: AppTest,
    *,
    start: str | None = None,
    goal: str | None = None,
    algorithm: str | None = None,
    scenario: Scenario | None = None,
    closed: list[str] | None = None,
) -> AppTest:
    """Set the given inputs by widget key (the rest keep their value), then press Search."""
    for key, value in (("start", start), ("goal", goal)):
        if value is not None:
            at.selectbox(key=key).set_value(value)
    for key, value in (("algorithm", algorithm), ("scenario", scenario)):
        if value is not None:
            at.radio(key=key).set_value(value)
    if closed is not None:
        at.multiselect(key="closed").set_value(closed)
    at.button(key="search").click().run()
    assert not at.exception
    return at


def _map_figure(at: AppTest) -> dict[str, Any]:
    """The figure sent to the map component (``mapview.route_map``)."""
    [data] = [
        e.proto.json for e in at.get("bidi_component") if e.proto.component_name == "route_map"
    ]
    return json.loads(json.loads(data))


def _metrics(at: AppTest) -> dict[str, str]:
    return {m.label: m.value for m in at.metric}


def test_starts_clean(at: AppTest) -> None:
    """All inputs are there; nothing is searched before Search is pressed."""
    sidebar_keys = {getattr(e, "key", None) for e in at.sidebar}
    assert set(INPUT_KEYS) <= sidebar_keys
    assert at.radio(key="algorithm").value == "GBFS"
    assert len(at.metric) == 0
    assert len(at.warning) == 0
    assert _map_figure(at)["data"], "the map shows from the start"


def test_search_shows_the_result(at: AppTest, network: RoadNetwork) -> None:
    _search(at, start="prishtine", goal="prizren", algorithm="GBFS")
    expected = run_search(network, "GBFS", "prishtine", "prizren", "distance", "normal")
    shown = _metrics(at)
    assert shown["Distance"] == metric_values(expected)["Distance"]
    assert shown["Cities expanded"] == metric_values(expected)["Cities expanded"]
    assert any(md.value.startswith("**Route:** Prishtinë → ") for md in at.markdown)
    assert len(at.dataframe) == 1
    assert len(at.info) == 0


def test_changed_inputs_keep_the_old_result_with_a_note(at: AppTest) -> None:
    _search(at, goal="prizren")
    before = _metrics(at)
    at.selectbox(key="goal").set_value("peje").run()
    assert [i.value for i in at.info] == ["Inputs changed: press Search to update the result."]
    assert _metrics(at) == before
    at.button(key="search").click().run()
    assert len(at.info) == 0
    assert _metrics(at) != before


def test_same_city_disables_search(at: AppTest) -> None:
    at.selectbox(key="goal").set_value("prishtine").run()
    assert [e.value for e in at.sidebar.error] == ["Pick two different cities."]
    assert at.button(key="search").disabled


def test_no_route_warning(at: AppTest, network: RoadNetwork) -> None:
    closed = _pair_roads(network, "dragash", "prizren")
    _search(at, start="dragash", goal="prishtine", algorithm="A*", closed=closed)
    [warning] = at.warning
    assert warning.value == "No route between Dragash and Prishtinë with the closed roads."
    assert _metrics(at)["Distance"] == "–"
    assert len(at.dataframe) == 0


def test_rbfs_limit_warning(at: AppTest, network: RoadNetwork) -> None:
    closed = _pair_roads(network, "leposaviq", "mitrovice")
    _search(at, start="prishtine", goal="leposaviq", algorithm="RBFS", closed=closed)
    [warning] = at.warning
    assert warning.value.startswith("RBFS stopped at its limit of")


def test_traffic_input_only_in_time_mode(at: AppTest) -> None:
    assert at.radio(key="scenario").disabled, "distance mode is the default"
    at.radio(key="mode").set_value(CostMode.TIME).run()
    assert not at.radio(key="scenario").disabled
    _search(at, scenario=Scenario.RUSH_HOUR)
    assert any("Rush hour" in c.value for c in at.caption)


# --- step replay ----------------------------------------------------------------------------------
STEP_BUTTONS = ("step_first", "step_previous", "step_next", "step_last")


def _shows_step(at: AppTest, result: SearchResult, step_no: int) -> bool:
    """The slider and the note both show this step."""
    notes = [md.value for md in at.markdown]
    return at.slider(key="step").value == step_no and step_text(result, step_no) in notes


def _disabled_buttons(at: AppTest) -> set[str]:
    return {key for key in STEP_BUTTONS if at.button(key=key).disabled}


def test_no_replay_before_the_first_search(at: AppTest) -> None:
    assert len(at.slider) == 0
    assert not any(md.value.startswith("Step ") for md in at.markdown)


def test_replay_opens_on_the_last_step_and_moves(at: AppTest, network: RoadNetwork) -> None:
    _search(at, start="prishtine", goal="prizren", algorithm="A*")
    result = run_search(network, "A*", "prishtine", "prizren", "distance", "normal")
    last = len(result.trace)
    assert last > 3
    assert _shows_step(at, result, last)
    assert _disabled_buttons(at) == {"step_next", "step_last"}

    at.button(key="step_previous").click().run()
    assert _shows_step(at, result, last - 1)
    assert _disabled_buttons(at) == set()
    at.button(key="step_first").click().run()
    assert _shows_step(at, result, 1)
    assert _disabled_buttons(at) == {"step_first", "step_previous"}
    at.button(key="step_next").click().run()
    assert _shows_step(at, result, 2)
    at.slider(key="step").set_value(3).run()
    assert _shows_step(at, result, 3)
    at.button(key="step_last").click().run()
    assert _shows_step(at, result, last)
    assert not at.exception


def test_the_map_changes_with_the_step(at: AppTest) -> None:
    _search(at, algorithm="A*")
    last = _map_figure(at)
    at.button(key="step_first").click().run()
    first = _map_figure(at)
    assert first["data"] != last["data"]
    assert first["layout"]["uirevision"] == last["layout"]["uirevision"], "this keeps the zoom"


def test_only_a_new_search_resets_the_step(at: AppTest, network: RoadNetwork) -> None:
    _search(at, goal="prizren", algorithm="A*")
    at.button(key="step_first").click().run()
    at.selectbox(key="goal").set_value("peje").run()
    old = run_search(network, "A*", "prishtine", "prizren", "distance", "normal")
    assert _shows_step(at, old, 1), "changing an input keeps the old replay"
    at.button(key="search").click().run()
    new = run_search(network, "A*", "prishtine", "peje", "distance", "normal")
    assert _shows_step(at, new, len(new.trace))


def test_single_step_trace_has_no_controls(at: AppTest, network: RoadNetwork) -> None:
    """A cut-off start is expanded and nothing else happens; a slider with one value fails."""
    closed = _pair_roads(network, "dragash", "prizren")
    _search(at, start="dragash", goal="prishtine", algorithm="GBFS", closed=closed)
    assert len(at.slider) == 0
    assert any(md.value.startswith("Step 1 of 1: Expand Dragash") for md in at.markdown)
    _search(at, closed=[])
    assert len(at.slider) == 1, "the controls come back"


def test_truncated_trace_says_so(at: AppTest, network: RoadNetwork) -> None:
    note = f"Only the first {MAX_TRACE_STEPS:,} steps are recorded"
    _search(at, start="prishtine", goal="leposaviq", algorithm="RBFS")
    assert not any(c.value.startswith(note) for c in at.caption)
    _search(at, closed=_pair_roads(network, "leposaviq", "mitrovice"))
    assert at.slider(key="step").value == MAX_TRACE_STEPS
    assert any(c.value.startswith(note) for c in at.caption)


# --- comparison of all algorithms -----------------------------------------------------------------
def _explanation(at: AppTest) -> str:
    """The text of the explanation box, with the Markdown escapes removed."""
    [text] = [md.value for md in at.markdown if md.value.startswith("- ")]
    return text.replace("\\*", "*")


def test_all_compares_the_four_algorithms(at: AppTest, network: RoadNetwork) -> None:
    _search(at, start="peje", goal="gjilan", algorithm=ALL)
    results = run_all(network, "peje", "gjilan", "distance", "normal")
    [table] = at.dataframe
    shown = table.value.drop(columns="Runtime (ms)").to_dict("records")
    expected = comparison_rows(results, network.cities)
    assert shown == [{k: v for k, v in r.items() if k != "Runtime (ms)"} for r in expected]
    assert len(at.get("plotly_chart")) == 1, "the bar charts"
    routes = {t["name"] for t in _map_figure(at)["data"] if t["name"].endswith(" route")}
    assert routes == {f"{name} route" for name in ALGORITHM_ORDER}
    assert _explanation(at) == "\n".join(f"- {point}" for point in explain_all(results))
    assert len(at.metric) == 0


def test_explanation_escapes_the_star_of_a_star(at: AppTest) -> None:
    _search(at, start="peje", goal="gjilan", algorithm=ALL)
    [text] = [md.value for md in at.markdown if md.value.startswith("- ")]
    assert text.count("A*") == 0
    assert text.count(r"A\*") >= 2


def test_all_replays_the_chosen_algorithm(at: AppTest, network: RoadNetwork) -> None:
    _search(at, start="peje", goal="gjilan", algorithm=ALL)
    results = run_all(network, "peje", "gjilan", "distance", "normal")
    assert at.radio(key="replay").value == "GBFS"
    assert _shows_step(at, results["GBFS"], len(results["GBFS"].trace))
    at.button(key="step_first").click().run()
    at.radio(key="replay").set_value("A*").run()
    assert _shows_step(at, results["A*"], len(results["A*"].trace)), "a new replay starts over"
    assert not at.exception


def test_all_without_a_route_warns_once_per_message(at: AppTest, network: RoadNetwork) -> None:
    closed = _pair_roads(network, "leposaviq", "mitrovice")
    _search(at, start="prishtine", goal="leposaviq", algorithm=ALL, closed=closed)
    no_route, limit = (w.value for w in at.warning)
    assert no_route.startswith("No route between Prishtinë and Leposaviq")
    assert limit.startswith("RBFS stopped at its limit of")
    [table] = at.dataframe
    assert table.proto.placeholder == "–", "missing values never read None"


def test_all_from_a_cut_off_start(at: AppTest, network: RoadNetwork) -> None:
    """GBFS has a single step (no slider), RBFS has two: switching must not fail."""
    closed = _pair_roads(network, "dragash", "prizren")
    _search(at, start="dragash", goal="prishtine", algorithm=ALL, closed=closed)
    assert len(at.warning) == 1
    assert len(at.slider) == 0
    at.radio(key="replay").set_value("RBFS").run()
    assert at.slider(key="step").value == 2
    at.radio(key="replay").set_value("BFS").run()
    assert len(at.slider) == 0
    assert not at.exception


def test_switching_between_all_and_one(at: AppTest, network: RoadNetwork) -> None:
    _search(at, algorithm=ALL)
    at.radio(key="algorithm").set_value("BFS").run()
    assert len(at.info) == 1
    assert len(at.metric) == 0, "the comparison stays until Search is pressed"
    at.button(key="search").click().run()
    assert len(at.metric) == 5
    assert len(at.get("plotly_chart")) == 0
    assert "replay" not in {r.key for r in at.radio}
    result = run_search(network, "BFS", "prishtine", "prizren", "distance", "normal")
    assert _explanation(at) == "\n".join(f"- {point}" for point in explain_one(result))
