# Project status

_Last updated: 2026-12-22_

## Current phase

**Phase 4 (basic UI) done 2026-12-22; next is Phase 5: full UI.** The app runs with `uv run streamlit run app.py` (from `kosovo-route-finder/`); the author checked it by hand. The plan and the build log of each step are in `PHASE4_UI.md`. Before that: All steps of `docs/IMPLEMENTATION.md` are done (2026-12-22). The OSRM tool (step 2b) is built, and the author ran it on 2026-12-22: `roads.json` now has 57 real roads (D-036, D-037). All four algorithms (BFS, GBFS, A\*, RBFS) are implemented and proven against the Dijkstra oracle on all 870 pairs × 4 configs. The `search.py` facade (`run_search`, `run_all`) is built and tested (2026-12-22). The story checks (step 9) pass on the real km. Design choices are collected in D-034.

## What exists

- `docs/Kosovo-route-finder-spec.md` — full spec (see it for requirements)
- `docs/` memory files (`README.md`, `STATUS.md`, `PLAN.md`, `DECISIONS.md`, `IMPLEMENTATION.md`, `DATA.md`, `PHASE4_UI.md`)
- `CLAUDE.md` — guidance for Claude Code
- `.gitignore` at repo root (Python, uv, tool caches, coverage, secrets, editors, Word lock files). `uv.lock`, `requirements.txt`, `data/raw/osrm/` and `results/` stay tracked on purpose.
- Git repo on `main`; the author commits (D-003). The core and the OSRM data are committed; Phase 4 is not committed yet.
- `kosovo-route-finder/tools/fetch_roads.py`: the one-time OSRM tool (offline by default; `--fetch` goes online).
- `kosovo-route-finder/data/`: `cities.json` (30), `road_pairs.json` (47), `roads.json` (57 OSRM roads: 47 pairs + 10 alternatives), `road_geometry.json`, `roads_review.md`, cache in `raw/osrm/` (47 files)
- App project `kosovo-route-finder/` (uv `--package` skeleton, Python 3.13). `pyproject.toml` has all deps and the tool config (D-025). The package holds the full core: `config`, `enums`, `geo`, `graph`, `traffic`, `heuristics`, `result`, `algorithms/` (BFS, GBFS, A\*, RBFS) and the `search` facade.
- Phase 4 UI (2026-12-22):
  - `app.py`: the Streamlit page; results change only on Search (D-040)
  - `mapdata.py`: road shapes and the border; both files optional
  - `display.py`: UI text
  - `viz.py`: the offline Plotly map
  - the colours in `config.py`
  - `.streamlit/config.toml`
  - `data/kosovo_border.geojson` (geoBoundaries, CC BY-SA 2.0)

## Phase progress

| # | Phase                 | Status      |
| - | --------------------- | ----------- |
| 1 | Data + graph          | done (2026-12-22; OSRM data fetched) |
| 2 | Algorithms            | done (2026-12-22, facade included) |
| 3 | Costs + heuristics    | done (2026-12-21) |
| 4 | Basic UI              | done (2026-12-22, `PHASE4_UI.md`) |
| 5 | Full UI               | next: plan first, like `PHASE4_UI.md` |
| 6 | Experiments script    | not started |
| 7 | Polish                | not started |

## Tests

341 passing (2026-12-22, on the real data). Coverage is 100% (branches included, `tools/` too). Files: `test_package`, `test_data`, `test_geo`, `test_traffic`, `test_graph`, `test_heuristics`, `test_reference`, `test_common`, `test_bfs`, `test_gbfs`, `test_astar`, `test_rbfs`, `test_search`, `test_fetch_roads`, `test_config`, `test_mapdata`, `test_display`, `test_viz`, `test_app` (`AppTest`, about 3 s). The default run takes about 9 s. Before step 10, the code was fuzzed (core and app, thrown away after), run in shuffled order and checked with extra lint rules (`PHASE4_UI.md`). Story checks: `pytest -m story` → 21 passing in about 2.6 s (`test_story`, D-033). The heuristic is proven admissible and consistent on the real data in all 4 configs.

## Known issues / data caveats

- **RBFS can't prove "no path".** Under a closure that cuts a city off, RBFS stops at the 200,000-expansion cap with `status = limit` (D-031). The UI words it as a limit, not as "no path" (`display.status_message`).

- City coordinates: approved as-is from the spec (D-020).
- Road data is real (OSRM, D-036, D-037) and accepted as it is (D-038). Optional: alternatives' `base_traffic` in `data/road_overrides.json` (D-024) for a rush-hour road-switch example.
- Whether to add city pairs is still open (O-07); motorways skirting towns are kept (D-037).
- The hop table rounds each road to 0.1 min, so its sum can differ from the total card by up to 0.05 per road (accepted).
- `.streamlit/config.toml` has `server.address = "localhost"`; check it before a Streamlit Cloud deploy (PLAN risks).
