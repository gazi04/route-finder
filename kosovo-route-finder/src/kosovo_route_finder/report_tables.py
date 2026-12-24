"""The report's tables in Albanian, and a Word file with all of them (PHASE6_EXPERIMENTS.md step 8).

``build_tables`` turns the tables of ``experiments`` into headers and formatted text. ``save_docx``
writes them as real Word tables, ready to copy into the report; the captions number themselves.
"""

import io
import re
import zipfile
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.table import Table, _Cell

from kosovo_route_finder.display import ALGORITHM_ORDER
from kosovo_route_finder.experiments import EXTRA_BANDS, ROUTE_SEPARATOR
from kosovo_route_finder.graph import RoadNetwork
from kosovo_route_finder.report_charts import CASE_ROUTES
from kosovo_route_finder.report_labels import (
    CASE_LABELS,
    COLUMN_LABELS,
    CONFIG_LABELS,
    EVENT_LABELS,
    ROLE_LABELS,
    STATUS_LABELS,
    TABLE_CAPTIONS,
    TABLE_WORD,
    number,
)

#: Text width of an A4 page with 2.5 cm margins.
PAGE_WIDTH_CM = 16.0
MARGIN_CM = 2.5
FONT_SIZE = 8.5
HEADER_SIZE = 8.0
FONT = "Times New Roman"
#: Left and right inside each cell; Word's own 0.19 cm would break long header words.
CELL_MARGIN_CM = 0.1
HEADER_FILL = "E8ECEF"

#: Cities of the frontier shown per step; the first ones decide what happens next.
FRONTIER_SHOWN = 3

_BAND_COLUMNS = ("optimal", *EXTRA_BANDS)


class ReportTable(NamedTuple):
    """One table as text. ``widths`` are relative; ``groups`` counts the leading columns whose
    equal neighbours become one cell; ``numeric`` columns are right-aligned."""

    key: str
    headers: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]
    widths: tuple[float, ...]
    groups: int
    numeric: frozenset[int]


# --- content --------------------------------------------------------------------------------------
def _records(table: pd.DataFrame) -> list[dict[str, Any]]:
    return [{str(k): v for k, v in row.items()} for row in table.to_dict("records")]


def _by_algorithm(key: str, table: pd.DataFrame, columns: Mapping[str, int]) -> ReportTable:
    """Configuration, algorithm and the given number columns (name -> decimals)."""
    rows = tuple(
        (
            CONFIG_LABELS[row["config"]],
            row["algorithm"],
            *(number(row[column], decimals) for column, decimals in columns.items()),
        )
        for row in _records(table)
    )
    return ReportTable(
        key,
        tuple(COLUMN_LABELS[c] for c in ("config", "algorithm", *columns)),
        rows,
        (1.5, 1.0, *[1.15] * len(columns)),
        groups=1,
        numeric=frozenset(range(2, 2 + len(columns))),
    )


def _traffic_table(traffic: pd.DataFrame) -> ReportTable:
    """One row per change of traffic, one column per algorithm: ``108 (12,4%)``."""
    changes: dict[tuple[str, str], dict[str, str]] = {}
    for row in _records(traffic):
        cell = f"{number(row['changed'])} ({number(row['changed_pct'], 1)}%)"
        changes.setdefault((row["before"], row["after"]), {})[row["algorithm"]] = cell
    return ReportTable(
        "traffic",
        (COLUMN_LABELS["before"], COLUMN_LABELS["after"], *ALGORITHM_ORDER),
        tuple(
            (CONFIG_LABELS[before], CONFIG_LABELS[after], *(cells[a] for a in ALGORITHM_ORDER))
            for (before, after), cells in changes.items()
        ),
        (2.2, 2.2, 0.8, 1.1, 1.1, 0.8),
        groups=0,
        numeric=frozenset(range(2, 6)),
    )


def _cutoff_table(cutoff: pd.DataFrame, network: RoadNetwork) -> ReportTable:
    columns = ("city", "closed_roads", "algorithm", "status", "nodes_expanded")
    return ReportTable(
        "cutoff",
        tuple(COLUMN_LABELS[c] for c in columns),
        tuple(
            (
                network.cities[row["city"]].name,
                number(row["closed_roads"]),
                row["algorithm"],
                STATUS_LABELS[row["status"]],
                number(row["nodes_expanded"]),
            )
            for row in _records(cutoff)
        ),
        (1.2, 1.0, 1.0, 2.2, 1.2),
        groups=2,
        numeric=frozenset({4}),
    )


def _cases_table(cases: pd.DataFrame) -> ReportTable:
    """The two algorithms each case compares; ``cases.csv`` has all four."""
    # Normal traffic before rush hour, and the algorithm a case is about before A*.
    roles = {role: i for i, role in enumerate(("before", "case", "reverse"))}
    keys = {key: i for i, key in enumerate(CASE_LABELS)}
    shown = [row for row in _records(cases) if row["algorithm"] in CASE_ROUTES[row["case"]]]
    shown.sort(
        key=lambda row: (
            keys[row["case"]],
            roles[row["role"]],
            CASE_ROUTES[row["case"]].index(row["algorithm"]),
        )
    )
    rows = []
    for row in shown:
        search = CONFIG_LABELS[row["config"]]
        if row["role"] == "reverse":
            search += f" ({ROLE_LABELS['reverse'].lower()})"
        rows.append(
            (
                CASE_LABELS[row["case"]],
                search,
                row["algorithm"],
                row["route"].replace(ROUTE_SEPARATOR, " → "),
                number(row["path_km"], 1),
                number(row["path_minutes"], 1),
                number(row["extra_pct"], 1),
                number(row["nodes_expanded"]),
            )
        )
    columns = (
        "case",
        "config",
        "algorithm",
        "route",
        "path_km",
        "path_minutes",
        "extra_pct",
        "nodes_expanded",
    )
    return ReportTable(
        "cases",
        tuple(COLUMN_LABELS[c] for c in columns),
        tuple(rows),
        (1.5, 1.35, 1.05, 3.1, 1.05, 0.8, 0.9, 1.15),
        groups=2,
        numeric=frozenset(range(4, 8)),
    )


def _steps_table(steps: pd.DataFrame) -> ReportTable:
    """Every step of GBFS and A*, with the first cities of the frontier."""
    rows = []
    for row in _records(steps):
        waiting = row["frontier"].split(", ")
        frontier = ", ".join(waiting[:FRONTIER_SHOWN])
        if len(waiting) > FRONTIER_SHOWN:
            frontier += ", …"
        rows.append(
            (
                row["algorithm"],
                number(row["step"]),
                EVENT_LABELS[row["event"]],
                row["city"],
                *(number(row[value], 1) for value in ("g", "h", "f")),
                re.sub(r"(\d)\.(\d)", r"\1,\2", frontier),
            )
        )
    columns = ("algorithm", "step", "event", "city", "g", "h", "f", "frontier")
    return ReportTable(
        "case_steps",
        tuple(COLUMN_LABELS[c] for c in columns),
        tuple(rows),
        (1.05, 0.65, 1.35, 1.3, 0.6, 0.6, 0.6, 4.0),
        groups=1,
        numeric=frozenset({1, 4, 5, 6}),
    )


def build_tables(
    *,
    summary: pd.DataFrame,
    traffic: pd.DataFrame,
    directions: pd.DataFrame,
    runtime: pd.DataFrame,
    cutoff: pd.DataFrame,
    cases: pd.DataFrame,
    case_steps: pd.DataFrame,
    network: RoadNetwork,
) -> list[ReportTable]:
    """Every table of the report, in the order of ``TABLE_CAPTIONS``."""
    # A* and RBFS are always optimal, so their bands would only repeat the number of pairs.
    not_always_optimal = summary[summary["algorithm"].isin(["GBFS", "BFS"])]
    return [
        _by_algorithm(
            "work",
            summary,
            {
                "expanded_mean": 1,
                "expanded_median": 1,
                "expanded_max": 0,
                "re_expanded_mean": 1,
                "memory_mean": 1,
                "memory_max": 0,
            },
        ),
        _by_algorithm(
            "quality",
            summary,
            {
                "non_optimal": 0,
                "non_optimal_pct": 1,
                "extra_pct_mean": 1,
                "extra_pct_mean_worse": 1,
                "extra_pct_max": 1,
            },
        ),
        _by_algorithm("bands", not_always_optimal, dict.fromkeys(_BAND_COLUMNS, 0)),
        _traffic_table(traffic),
        _by_algorithm(
            "directions",
            directions,
            {"different_cost": 0, "one_way_optimal": 0, "difference_max": 1},
        ),
        _by_algorithm(
            "runtime", runtime, {"runtime_ms_mean": 3, "runtime_ms_median": 3, "median_vs_gbfs": 1}
        ),
        _cutoff_table(cutoff, network),
        _cases_table(cases),
        _steps_table(case_steps),
    ]


# --- Word -----------------------------------------------------------------------------------------
def _element(tag: str, **attributes: str) -> Any:
    element = OxmlElement(tag)
    for name, value in attributes.items():
        element.set(qn(f"w:{name}"), value)
    return element


def _add_caption(document: Any, table_no: int, text: str) -> None:
    """``Tabela 3. …`` above a table. The number is a Word field: it renumbers itself when the
    tables are copied or reordered, and Word can build a list of tables from it."""
    paragraph = document.add_paragraph(f"{TABLE_WORD} ", style="Caption")
    field = _element("w:fldSimple", instr=f" SEQ {TABLE_WORD} \\* ARABIC ")
    run = _element("w:r")
    shown = _element("w:t")
    shown.text = str(table_no)
    run.append(shown)
    field.append(run)
    paragraph._p.append(field)
    paragraph.add_run(f". {text}")
    paragraph.paragraph_format.keep_with_next = True


def _write(cell: _Cell, text: str, *, header: bool = False, right: bool = False) -> None:
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(text)
    run.bold = header
    run.font.size = Pt(HEADER_SIZE if header else FONT_SIZE)
    paragraph.paragraph_format.space_after = Pt(0)
    if right:
        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT


def _group_starts(rows: Sequence[Sequence[str]], column: int) -> list[int]:
    """Rows where a new cell starts in a grouped column: its value or one to its left changes."""
    return [
        i for i, row in enumerate(rows) if i == 0 or row[: column + 1] != rows[i - 1][: column + 1]
    ]


def _add_table(document: Any, content: ReportTable) -> None:
    columns = range(len(content.headers))
    table: Table = document.add_table(rows=1 + len(content.rows), cols=len(columns))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    margins = _element("w:tblCellMar")
    for side in ("left", "right"):
        margins.append(_element(f"w:{side}", w=str(round(CELL_MARGIN_CM * 567)), type="dxa"))
    # The schema wants the margins right before the table's "look", if it has one.
    properties = table._tbl.tblPr
    look = properties.find(qn("w:tblLook"))
    properties.insert(len(properties) if look is None else properties.index(look), margins)
    unit = PAGE_WIDTH_CM / sum(content.widths)
    grid = [[row.cells[c] for c in columns] for row in table.rows]
    for c in columns:
        table.columns[c].width = Cm(content.widths[c] * unit)
        for cells in grid:
            cells[c].width = Cm(content.widths[c] * unit)

    for c, header in enumerate(content.headers):
        _write(grid[0][c], header, header=True, right=c in content.numeric)
        shade = _element("w:shd", val="clear", color="auto", fill=HEADER_FILL)
        grid[0][c]._tc.get_or_add_tcPr().append(shade)
    table.rows[0]._tr.get_or_add_trPr().append(_element("w:tblHeader"))  # repeats on a new page
    for row in table.rows:
        row._tr.get_or_add_trPr().append(_element("w:cantSplit"))

    for c in columns:
        if c >= content.groups:
            for r, values in enumerate(content.rows, start=1):
                _write(grid[r][c], values[c], right=c in content.numeric)
            continue
        starts = _group_starts(content.rows, c)
        for first, after in zip(starts, [*starts[1:], len(content.rows)], strict=True):
            cell = grid[first + 1][c].merge(grid[after][c])
            _write(cell, content.rows[first][c])

    # A page may only break before a row that starts a group; without groups, not at all.
    starts = set(_group_starts(content.rows, 0)) if content.groups else {0}
    for r in range(len(content.rows)):
        follows = r + 1 < len(content.rows) and r + 1 not in starts
        for paragraph in (p for cell in grid[r + 1] for p in cell.paragraphs):
            paragraph.paragraph_format.keep_with_next = follows


def _fixed_dates(data: bytes) -> bytes:
    """The same Word file without the time of writing in it, so equal tables give equal bytes."""
    result = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as old, zipfile.ZipFile(result, "w") as new:
        for name in old.namelist():
            entry = zipfile.ZipInfo(name)  # dated 1980-01-01
            entry.compress_type = zipfile.ZIP_DEFLATED
            new.writestr(entry, old.read(name))
    return result.getvalue()


def save_docx(tables: Sequence[ReportTable], path: Path) -> None:
    """Write all tables, each with its caption above it."""
    document = Document()
    document.core_properties.author = ""
    document.core_properties.comments = ""
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21.0), Cm(29.7)
    section.left_margin = section.right_margin = Cm(MARGIN_CM)
    section.top_margin = section.bottom_margin = Cm(MARGIN_CM)
    for name in ("Normal", "Caption"):
        style: Any = document.styles[name]
        style.font.name = FONT
        style.font.color.rgb = RGBColor(0, 0, 0)
    language = _element("w:lang", val="sq-AL")  # or Word marks every word as misspelt
    document.styles["Normal"].element.get_or_add_rPr().append(language)
    for table_no, content in enumerate(tables, start=1):
        _add_caption(document, table_no, TABLE_CAPTIONS[content.key])
        _add_table(document, content)
        document.add_paragraph()
    buffer = io.BytesIO()
    document.save(buffer)
    path.write_bytes(_fixed_dates(buffer.getvalue()))
