# Project status

_Last updated: 2026-12-22_

## Current phase

**Core done (phases 1–3); next is Phase 4: basic UI.** All steps of `docs/IMPLEMENTATION.md` are done (2026-12-22). The OSRM tool (step 2b) is built, and the author ran it on 2026-12-22: `roads.json` now has 57 real roads (D-036, D-037). All four algorithms (BFS, GBFS, A\*, RBFS) are implemented and proven against the Dijkstra oracle on all 870 pairs × 4 configs. The `search.py` facade (`run_search`, `run_all`) is built and tested (2026-12-22). The story checks (step 9) pass on the real km. Design choices are collected in D-034.

## What exists

- `docs/Kosovo-route-finder-spec.md` — full spec (see it for requirements)
- `docs/` memory files (`README.md`, `STATUS.md`, `PLAN.md`, `DECISIONS.md`, `IMPLEMENTATION.md`, `DATA.md`)
- `CLAUDE.md` — guidance for Claude Code
- `.gitignore` at repo root (Python, uv, tool caches, coverage, secrets, editors, Word lock files). `uv.lock`, `requirements.txt`, `data/raw/osrm/` and `results/` stay tracked on purpose.
- Git repo on `main`; the author commits (D-003). Steps 6–10 and 2b are not committed yet.
- `kosovo-route-finder/tools/fetch_roads.py`: the one-time OSRM tool (offline by default; `--fetch` goes online).
- `kosovo-route-finder/data/`: `cities.json` (30), `road_pairs.json` (47), `roads.json` (57 OSRM roads: 47 pairs + 10 alternatives), `road_geometry.json`, `roads_review.md`, cache in `raw/osrm/` (47 files)
- App project `kosovo-route-finder/` (uv `--package` skeleton, Python 3.13). `pyproject.toml` has all deps and the tool config (D-025). The package holds the full core: `config`, `enums`, `geo`, `graph`, `traffic`, `heuristics`, `result`, `algorithms/` (BFS, GBFS, A\*, RBFS) and the `search` facade.

## Phase progress

| # | Phase                 | Status      |
| - | --------------------- | ----------- |
| 1 | Data + graph          | done (2026-12-22; OSRM tool built, online run pending) |
| 2 | Algorithms            | done (2026-12-22, facade included) |
| 3 | Costs + heuristics    | done (2026-12-21) |
| 4 | Basic UI              | not started |
| 5 | Full UI               | not started |
| 6 | Experiments script    | not started |
| 7 | Polish                | not started |

## Tests

275 passing (2026-12-22, on the real data). Coverage is 100% (branches included, `tools/` too). Files: `test_package`, `test_data`, `test_geo`, `test_traffic`, `test_graph`, `test_heuristics`, `test_reference`, `test_common`, `test_bfs`, `test_gbfs`, `test_astar`, `test_rbfs`, `test_search`, `test_fetch_roads`. Story checks: `pytest -m story` → 21 passing in about 2.6 s (`test_story`, D-033). The heuristic is proven admissible and consistent on the real data in all 4 configs.

## Known issues / data caveats

- **RBFS can't prove "no path".** Under a closure that cuts a city off, RBFS stops at the 200,000-expansion cap with `status = limit` (D-031). The UI must word this as "search limit reached", not "no path".

- City coordinates: approved as-is from the spec (D-020).
- Road data is real (OSRM, D-036, D-037) and accepted as it is (D-038). Optional: alternatives' `base_traffic` in `data/road_overrides.json` (D-024) for a rush-hour road-switch example.
- Whether to add city pairs is still open (O-07); motorways skirting towns are kept (D-037).
- `kosovo_border.geojson` not yet downloaded; approved for Phase 4 (geoBoundaries, D-039).
