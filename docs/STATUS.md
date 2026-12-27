# Project status

_Last updated: 2026-12-26_

## Current phase

**All build phases are done; Phase 7 (polish) finished 2026-12-24 (`PHASE7_POLISH.md`). The Albanian report `Raporti.docx` has a full first version (all chapters and the abstract, 2026-12-25, D-053). Next is the author's review.** The app runs with `uv run streamlit run app.py` (from `kosovo-route-finder/`). It has the step replay, the "All" comparison, the bar charts and the explanation box. Plans and build logs: `PHASE4_UI.md`, `PHASE5_UI.md`.

**Open for the author:** run the demo checklist (`PHASE5_UI.md`, step 9) with Wi-Fi off. Postponed on 2026-12-23; Claude reminds them. Claude's own run in a headless browser passed.

**Also open for the author:** check the rest of the Albanian wording, the charts and the cases in `results/report/` (the configuration names are settled, D-047), and open `tables.docx` once in Word.

The core is finished (`IMPLEMENTATION.md`, 2026-12-22): four algorithms proven against the Dijkstra oracle on all 870 pairs × 4 configs, the `search.py` facade, and real OSRM road data (57 roads, D-036, D-037). Design choices are collected in D-034.

## What exists

- `docs/Kosovo-route-finder-spec.md` — full spec (see it for requirements)
- `docs/` memory files (`README.md`, `STATUS.md`, `PLAN.md`, `DECISIONS.md`, `IMPLEMENTATION.md`, `DATA.md`, `PHASE4_UI.md`, `PHASE5_UI.md`, `PHASE6_EXPERIMENTS.md`, `PHASE7_POLISH.md`, `RESULTS.md`, `REPORT_OUTLINE.md`, `REPORT_CHECK.md`)
- `CLAUDE.md` — guidance for Claude Code
- `.gitignore` at repo root (Python, uv, tool caches, coverage, secrets, editors, Word lock files). `uv.lock`, `requirements.txt`, `data/raw/osrm/` and `results/` stay tracked on purpose.
- Git repo on `main`; the author commits (D-003). Phases 1–7 are committed (2026-12-25). `main` has no upstream branch on this computer: check that GitHub is up to date.
- `kosovo-route-finder/tools/fetch_roads.py`: the one-time OSRM tool (offline by default; `--fetch` goes online).
- `kosovo-route-finder/data/`: `cities.json` (30), `road_pairs.json` (47), `roads.json` (57 OSRM roads: 47 pairs + 10 alternatives), `road_geometry.json`, `roads_review.md`, cache in `raw/osrm/` (47 files)
- App project `kosovo-route-finder/` (uv `--package` skeleton, Python 3.13). `pyproject.toml` has all deps and the tool config (D-025). The package holds the full core: `config`, `enums`, `geo`, `graph`, `traffic`, `heuristics`, `result`, `algorithms/` (BFS, GBFS, A\*, RBFS) and the `search` facade.
- UI (Phase 4 2026-12-22, Phase 5 2026-12-23):
  - `app.py`: the Streamlit page; results change only on Search (D-040)
  - `mapdata.py`: road shapes and the border; both files optional
  - `display.py`: UI text, step text and city hover
  - `viz.py`: the offline Plotly map, and the comparison bar charts (Phase 5)
  - `compare.py`: comparison table and explanation text (Phase 5)
  - `mapview.py`: shows the map and keeps its zoom (Phase 5, D-043)
  - the colours in `config.py`
  - `.streamlit/config.toml`
  - `data/kosovo_border.geojson` (geoBoundaries, CC BY-SA 2.0)
- Phase 6 (2026-12-23): `experiments.py`, the all-pairs runner (13,920 searches × 5 in about 9 s), the summaries and the 5 example cases; `report_labels.py`, the Albanian texts (author's wording check open); `report_charts.py`, six PNG charts and five route maps; `report_tables.py`, nine Albanian tables in one Word file. `uv run python -m kosovo_route_finder.experiments` writes everything to `results/` (about 18 s; last run 2026-12-23, plugged in)
- Phase 7 (2026-12-24): both READMEs, `requirements.txt` with its test, three screenshots. Clean installs with pip and with uv work
- Report preparation (2026-12-24): approved outline (D-049) and sources in `REPORT_OUTLINE.md`; the papers are in `literature/` (ignored by git). `Raporti.docx` is complete in a first version (2026-12-25, D-053): 42 pages, contents plus lists of figures and tables, 14 sources, 17 figures, 16 tables, 2 pseudocode listings and 1 code listing. Checked: citations against the source pages, tables against the CSV files, DOIs against Crossref, layout in LibreOffice. All chapters and the abstract had a style review on 2026-12-26 (still 42 pages). The author approved the edits of chapters 1 to 4 one by one; those of chapters 5, 6 and the abstract were applied directly and wait for the author's reading. **Not yet opened in Word, and the wording is not yet reviewed by the author**
- `docs/report-figures/`: `draw_figures.py` and the three report figures the experiments don't make (example graph, network map, architecture)

## Phase progress

| # | Phase                 | Status      |
| - | --------------------- | ----------- |
| 1 | Data + graph          | done (2026-12-22; OSRM data fetched) |
| 2 | Algorithms            | done (2026-12-22, facade included) |
| 3 | Costs + heuristics    | done (2026-12-21) |
| 4 | Basic UI              | done (2026-12-22, `PHASE4_UI.md`) |
| 5 | Full UI               | done (2026-12-23, `PHASE5_UI.md`; author's demo run open) |
| 6 | Experiments script    | done (2026-12-23, `PHASE6_EXPERIMENTS.md`, `RESULTS.md`; author's check open) |
| 7 | Polish                | done (2026-12-24, `PHASE7_POLISH.md`) |

## Tests

498 passing (2026-12-24, on the real data). Coverage is 100% (branches included, `tools/` too). Files: `test_package`, `test_data`, `test_geo`, `test_traffic`, `test_graph`, `test_heuristics`, `test_reference`, `test_common`, `test_bfs`, `test_gbfs`, `test_astar`, `test_rbfs`, `test_search`, `test_fetch_roads`, `test_config`, `test_mapdata`, `test_display`, `test_viz`, `test_compare`, `test_experiments`, `test_report_labels`, `test_report_charts`, `test_report_tables`, `test_requirements`, `test_app` (`AppTest`). The default run takes about 1 to 1.5 minutes with coverage. The app was also fuzzed at the end of Phases 4 and 5 (thrown away after; results in `PHASE4_UI.md` and `PHASE5_UI.md`). The map's JavaScript is checked only in a browser (D-043). Story checks: `pytest -m story` → 26 passing in about 8 s (`test_story`, D-033). The heuristic is proven admissible and consistent on the real data in all 4 configs.

Tests rerun 2026-12-25: 498 + 26 passing, 100% coverage. Last full check 2026-12-24: ruff and pyrefly clean, and a rerun of the experiments gives the same CSV files (only runtimes differ). The spec was compared part by part: every part is built or changed by a decision (table in `PHASE7_POLISH.md` §8).

## Known issues / data caveats

- **RBFS can't prove "no path".** Under a closure that cuts a city off, RBFS stops at the 200,000-expansion cap with `status = limit` (D-031). The UI words it as a limit, not as "no path" (`display.status_message`).

- City coordinates: approved as-is from the spec (D-020).
- Road data is real (OSRM, D-036, D-037) and accepted as it is (D-038). Optional: alternatives' `base_traffic` in `data/road_overrides.json` (D-024) for a rush-hour road-switch example.
- The 47 city pairs are final (D-045); motorways skirting towns are kept (D-037).
- The hop table rounds each road to 0.1 min, so its sum can differ from the total card by up to 0.05 per road (accepted).
- `.streamlit/config.toml` has `server.address = "localhost"`; check it before a Streamlit Cloud deploy (PLAN risks).
