"""End-to-end smoke tests of the Streamlit page, driven by ``streamlit.testing.v1.AppTest``.

The figure and the text are unit-tested in ``test_viz`` / ``test_display``; these tests check
the wiring: inputs, the Search flow (D-040), messages and the result cards.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from kosovo_route_finder.display import metric_values
from kosovo_route_finder.enums import CostMode, Scenario
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.search import run_search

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


def _metrics(at: AppTest) -> dict[str, str]:
    return {m.label: m.value for m in at.metric}


def test_starts_clean(at: AppTest) -> None:
    """All inputs are there; nothing is searched before Search is pressed."""
    sidebar_keys = {getattr(e, "key", None) for e in at.sidebar}
    assert set(INPUT_KEYS) <= sidebar_keys
    assert at.radio(key="algorithm").value == "GBFS"
    assert len(at.metric) == 0
    assert len(at.warning) == 0
    assert len(at.get("plotly_chart")) == 1, "the map shows from the start"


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
    assert "Rush hour" in at.caption[0].value
