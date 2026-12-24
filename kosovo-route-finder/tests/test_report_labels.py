"""The report's Albanian labels: nothing the experiments produce is left without one."""

import math
from types import MappingProxyType

import pandas as pd
import pytest

from kosovo_route_finder import report_labels
from kosovo_route_finder.enums import Event, Status
from kosovo_route_finder.experiments import (
    CONFIGS,
    EXTRA_BANDS,
    Case,
    case_steps,
    cases_table,
    pick_cases,
    run_cutoff,
    run_experiments,
    summarise,
    summarise_directions,
    summarise_hops,
    summarise_runtime,
    summarise_traffic,
)
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.report_labels import (
    CASE_LABELS,
    COLUMN_LABELS,
    CONFIG_LABELS,
    EVENT_LABELS,
    ROLE_LABELS,
    STATUS_LABELS,
    number,
)

#: Together these fit all five case rules.
PAIRS = [
    ("prishtine", "kline"),
    ("kline", "prishtine"),
    ("kline", "prizren"),
    ("prizren", "kline"),
    ("mitrovice", "shtime"),
    ("shtime", "mitrovice"),
]


@pytest.fixture(scope="module")
def tables(network: RoadNetwork) -> dict[str, pd.DataFrame]:
    """Every table of the experiments, on a few pairs."""
    results = run_experiments(network, PAIRS, repeats=1)
    cases = pick_cases(results, network)
    return {
        "summary": summarise(results),
        "runtime": summarise_runtime(results),
        "hops": summarise_hops(results),
        "traffic": summarise_traffic(results),
        "directions": summarise_directions(results),
        "cutoff": run_cutoff(network),
        "cases": cases_table(cases, results, network),
        "case_steps": case_steps(Case("gbfs_worst", "distance", *PAIRS[0], 0), network),
    }


def test_every_column_has_a_label(tables: dict[str, pd.DataFrame]) -> None:
    used = {column for table in tables.values() for column in table.columns}
    assert used <= set(COLUMN_LABELS), "columns without a label"
    assert set(COLUMN_LABELS) <= used, "labels never used"
    assert set(EXTRA_BANDS) <= set(COLUMN_LABELS)


def test_every_value_has_a_label(tables: dict[str, pd.DataFrame]) -> None:
    assert list(CONFIG_LABELS) == list(CONFIGS)
    assert list(STATUS_LABELS) == list(Status)
    assert list(EVENT_LABELS) == list(Event)
    assert list(CASE_LABELS) == list(tables["cases"]["case"].unique()), "same cases, same order"
    assert set(ROLE_LABELS) == set(tables["cases"]["role"])


def test_labels_are_filled_and_distinct() -> None:
    """Two columns or rows with the same text couldn't be told apart."""
    mappings = {k: v for k, v in vars(report_labels).items() if isinstance(v, MappingProxyType)}
    assert len(mappings) == 8
    for name, labels in mappings.items():
        assert all(label and label == label.strip() for label in labels.values()), name
        assert len(set(labels.values())) == len(labels), name


@pytest.mark.parametrize(
    ("value", "decimals", "text"),
    [
        (7, 0, "7"),
        (18.6, 1, "18,6"),
        (0.0084, 3, "0,008"),
        (870, 0, "870"),
        (11136, 0, "11\u00a0136"),
        (1234567.891, 2, "1\u00a0234\u00a0567,89"),
        (-3.25, 1, "-3,2"),
        (-0.01, 1, "0,0"),
        (0, 0, "0"),
        (100, 0, "100"),
        (math.nan, 1, "–"),
    ],
)
def test_number(value: float, decimals: int, text: str) -> None:
    assert number(value, decimals) == text
