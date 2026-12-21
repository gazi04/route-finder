# Project status

_Last updated: 2026-12-21_

## Current phase

**Pre-Phase 1: setup.** No application code yet. The core implementation plan is approved (`docs/IMPLEMENTATION.md`), and step 0 is done.

## What exists

- `docs/Kosovo-route-finder-spec.md` — full spec (see it for requirements)
- `docs/` memory files (`README.md`, `STATUS.md`, `PLAN.md`, `DECISIONS.md`, `IMPLEMENTATION.md`, `DATA.md`)
- `CLAUDE.md` — guidance for Claude Code
- `.gitignore` at repo root (Python, uv, tool caches, coverage, secrets, editors, Word lock files). `uv.lock`, `requirements.txt`, `data/raw/osrm/` and `results/` stay tracked on purpose.
- Git repo initialised on `main`, **no commits yet**
- App project `kosovo-route-finder/` (uv `--package` skeleton, Python 3.13). `pyproject.toml` has all deps and the tool config (D-025). `uv sync` works; ruff, pyrefly and pytest run clean, with no code or tests yet.

## Phase progress

| # | Phase                 | Status      |
| - | --------------------- | ----------- |
| 1 | Data + graph          | not started |
| 2 | Algorithms            | not started |
| 3 | Costs + heuristics    | not started |
| 4 | Basic UI              | not started |
| 5 | Full UI               | not started |
| 6 | Experiments script    | not started |
| 7 | Polish                | not started |

## Tests

None yet.

## Known issues / data caveats

- City coordinates: approved as-is from the spec (D-020).
- Road `km` values: placeholders (`haversine × 1.25`) until `tools/fetch_roads.py` fetches real values from OSRM (D-021). The author then spot-checks them in Google Maps.
- City pairs to include are still under review (O-07).
- `kosovo_border.geojson` not yet obtained.
