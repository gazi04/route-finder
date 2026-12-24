"""The report's tables: the right numbers in Albanian, and a Word file that holds them."""

import re
from pathlib import Path

import pandas as pd
import pytest
from docx import Document
from docx.oxml.ns import qn

from kosovo_route_finder.display import ALGORITHM_ORDER
from kosovo_route_finder.experiments import (
    CONFIGS,
    case_steps,
    cases_table,
    pick_cases,
    run_cutoff,
    run_experiments,
    summarise,
    summarise_directions,
    summarise_runtime,
    summarise_traffic,
)
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.report_labels import (
    CASE_LABELS,
    COLUMN_LABELS,
    CONFIG_LABELS,
    TABLE_CAPTIONS,
    number,
)
from kosovo_route_finder.report_tables import ReportTable, build_tables, save_docx

#: Together these fit all five case rules; two are in both directions.
PAIRS = [
    ("prishtine", "kline"),
    ("kline", "prishtine"),
    ("kline", "prizren"),
    ("prizren", "kline"),
    ("mitrovice", "shtime"),
]


@pytest.fixture(scope="module")
def inputs(network: RoadNetwork) -> dict[str, pd.DataFrame]:
    results = run_experiments(network, PAIRS, repeats=1)
    cases = pick_cases(results, network)
    return {
        "summary": summarise(results),
        "traffic": summarise_traffic(results),
        "directions": summarise_directions(results),
        "runtime": summarise_runtime(results),
        "cutoff": run_cutoff(network),
        "cases": cases_table(cases, results, network),
        "case_steps": case_steps(cases[0], network),
    }


@pytest.fixture(scope="module")
def tables(inputs: dict[str, pd.DataFrame], network: RoadNetwork) -> dict[str, ReportTable]:
    return {table.key: table for table in build_tables(**inputs, network=network)}


def test_every_caption_has_its_table(tables: dict[str, ReportTable]) -> None:
    assert list(tables) == list(TABLE_CAPTIONS)
    for table in tables.values():
        columns = len(table.headers)
        assert len(set(table.headers)) == columns
        assert len(table.widths) == columns
        assert {len(row) for row in table.rows} == {columns}
        assert max(table.numeric) < columns
        assert not {"", "nan", "None"} & {cell for row in table.rows for cell in row}


def test_numbers_are_albanian(tables: dict[str, ReportTable]) -> None:
    """Decimal commas everywhere, never a decimal point."""
    for table in tables.values():
        for row in table.rows:
            assert not any(re.search(r"\d\.\d", cell) for cell in row), row


@pytest.mark.parametrize(
    ("key", "source", "column", "decimals"),
    [
        ("work", "summary", "expanded_mean", 1),
        ("work", "summary", "memory_max", 0),
        ("quality", "summary", "extra_pct_mean_worse", 1),
        ("directions", "directions", "difference_max", 1),
        ("runtime", "runtime", "runtime_ms_median", 3),
    ],
)
def test_algorithm_tables(
    tables: dict[str, ReportTable],
    inputs: dict[str, pd.DataFrame],
    key: str,
    source: str,
    column: str,
    decimals: int,
) -> None:
    table = tables[key]
    names = [(CONFIG_LABELS[c], a) for c in CONFIGS for a in ALGORITHM_ORDER]
    assert [row[:2] for row in table.rows] == names
    shown = [row[table.headers.index(COLUMN_LABELS[column])] for row in table.rows]
    assert shown == [number(float(value), decimals) for value in inputs[source][column]]


def test_bands_add_up_to_the_pairs(tables: dict[str, ReportTable]) -> None:
    assert {row[1] for row in tables["bands"].rows} == {"GBFS", "BFS"}
    assert {sum(map(int, row[2:])) for row in tables["bands"].rows} == {len(PAIRS)}


def test_traffic_table(tables: dict[str, ReportTable], inputs: dict[str, pd.DataFrame]) -> None:
    traffic = inputs["traffic"]
    assert tables["traffic"].headers[2:] == ALGORITHM_ORDER
    cells = [cell for row in tables["traffic"].rows for cell in row[2:]]
    assert [int(cell.split()[0]) for cell in cells] == list(traffic["changed"])
    assert "0 (0,0%)" in cells


def test_cutoff_table(tables: dict[str, ReportTable]) -> None:
    dragash = [row for row in tables["cutoff"].rows if row[0] == "Dragash"]
    assert [row[4] for row in dragash] == ["29", "29", "200\u00a0000", "29"]


def test_cases_table(tables: dict[str, ReportTable]) -> None:
    """Only the two compared algorithms, A* second; normal traffic comes before rush hour."""
    rows = tables["cases"].rows
    assert list(dict.fromkeys(row[0] for row in rows)) == list(CASE_LABELS.values())
    assert all(row[2] == "A*" for row in rows[1::2])
    assert rows[0] == (
        "GBFS në rastin më të keq",
        "Sipas distancës",
        "GBFS",
        "Prishtinë → Suharekë → Malishevë → Drenas → Klinë",
        "152,4",
        "103,0",
        "119,0",
        "5",
    )
    assert rows[2][1] == "Sipas distancës (drejtimi i kundërt)"
    rush = [row[1] for row in rows if row[0] == CASE_LABELS["rush_hour"]]
    assert rush == [CONFIG_LABELS[c] for c in ("time_normal",) * 2 + ("time_rush_hour",) * 2]


def test_steps_table(tables: dict[str, ReportTable]) -> None:
    first = tables["case_steps"].rows[0]
    assert first == (
        "GBFS",
        "1",
        "Zgjerim",
        "Prishtinë",
        "–",
        "48,2",
        "–",
        "Suharekë (h=35,4), Obiliq (h=40,9), Fushë Kosovë (h=42,2), …",
    )


def test_short_frontier_is_shown_whole(
    inputs: dict[str, pd.DataFrame], network: RoadNetwork
) -> None:
    """No dots when nothing is left out."""
    steps = inputs["case_steps"].head(1).assign(frontier="Obiliq (h=40.9), Drenas (h=25.8)")
    table = build_tables(**{**inputs, "case_steps": steps}, network=network)[-1]
    assert table.rows[0][-1] == "Obiliq (h=40,9), Drenas (h=25,8)"


def test_docx(tables: dict[str, ReportTable], tmp_path: Path) -> None:
    """The file holds every caption and cell; writing it again gives the same bytes."""
    path = tmp_path / "tables.docx"
    save_docx(list(tables.values()), path)
    document = Document(str(path))
    captions = [
        "".join(t.text or "" for t in p._p.iter(qn("w:t")))
        for p in document.paragraphs
        if p.style is not None and p.style.name == "Caption"
    ]
    assert captions == [f"Tabela {i}. {c}" for i, c in enumerate(TABLE_CAPTIONS.values(), start=1)]
    for written, table in zip(document.tables, tables.values(), strict=True):
        rows = [tuple(cell.text for cell in row.cells) for row in written.rows]
        assert rows == [table.headers, *table.rows]  # a merged cell shows its text in each row

    again = tmp_path / "again.docx"
    save_docx(list(tables.values()), again)
    assert again.read_bytes() == path.read_bytes()


def test_docx_groups_are_merged(tables: dict[str, ReportTable], tmp_path: Path) -> None:
    """One cell per configuration, and none merged across two different cases."""
    path = tmp_path / "tables.docx"
    save_docx([tables["work"], tables["cases"]], path)
    work, cases = Document(str(path)).tables
    assert all(len(cell.paragraphs) == 1 for row in work.rows for cell in row.cells)
    assert len({row.cells[0]._tc for row in work.rows}) == 1 + len(CONFIGS)
    assert len({row.cells[1]._tc for row in cases.rows}) == 1 + 7
