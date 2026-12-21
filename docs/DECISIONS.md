# Decisions

Newest first. Format: decision, why, date. Decisions here override the spec.

## Decided

### D-025: Dependencies and tool configuration (2026-12-21)
All tools are set up in `kosovo-route-finder/pyproject.toml`:
- **Runtime** (`dependencies`): `streamlit`, `plotly`, `pandas`. The algorithm core itself imports the stdlib only.
- **`dev` group:** `pytest`, `pytest-cov`, `hypothesis` (random-graph tests), `ruff`, `pyrefly`, `networkx` (a second test oracle only; never imported by the package).
- **`report` group:** `matplotlib` (report PNGs; resolves O-04, so no kaleido) and `python-docx` (builds the Word report).
- Both groups are installed by default (`[tool.uv] default-groups`). Streamlit Cloud only needs the runtime deps.
- **ruff:** line length 100, target py313, rules `E W F I UP B SIM N PT RUF`, and `RUF001-003` ignored so en dashes and diacritics are allowed.
- **pyrefly:** checks `src` and `tests`.
- **pytest:** `--strict-markers --strict-config`; the `story` marker is deselected by default (`pytest -m story` runs it).
- **coverage:** branch coverage over `kosovo_route_finder`, with missing lines shown.

**Why:** the author asked to include and configure all the tools discussed. Versions are locked in `uv.lock`.

### D-024: Road `base_traffic` for alternatives is set deliberately by the author (2026-12-21)
Rush hour bumps every road touching a big city, so parallel roads only change rank when their `base_traffic` differs. The author sets these values, so that at least one rush-hour route change exists for the report. `test_story` checks this. Details are in `DATA.md`.

### D-023: Parallel roads are collapsed per search, to the cheapest (2026-12-21)
- `make_view` keeps, for each city pair, the cheapest open road under the active mode and scenario. Ties break by road id.
- Algorithms see a simple graph, so they need no changes and lose no speed.
- `SearchResult.path_roads` lists the road ids used.
- Closures apply per road id.
- **Why:** this models "a driver takes the best road between neighbouring cities". It makes traffic able to switch roads, and keeps the algorithms simple.

### D-022: Up to 3 roads per city pair, deduplicated (2026-12-21)
- Road ids are `<from>-<to>-<n>` (n = 1..3), and the loader checks for unique road ids instead of unique pairs.
- A route that passes within 2 km of another city is dropped, because it duplicates existing edges.
- An alternative is kept only if it overlaps a kept road ≤ 70%, **or** its km differs by > 5%.
- Each unordered pair is queried once.
- **Why:** the author wants real alternatives without duplicate roads.

### D-021: Road km and type come from OSRM, via a one-time tool (2026-12-21)
- `tools/fetch_roads.py` sends one OSRM request per hand-picked pair (with alternatives) and writes `data/roads.json`, `data/road_geometry.json` and `data/roads_review.md`.
- Raw responses are cached in `data/raw/osrm/`.
- Requests are limited to 1 per second, with a generic User-Agent; only coordinates are sent.
- Road type comes from the road ref: R → highway, M → main, other → regional.
- The app stays offline; only the tool goes online.
- **Why:** real km values without brute force, and a small graph of main inter-city roads only.

### D-020: Cities come from the spec (2026-12-21)
The author approved the spec §4.1 cities and coordinates as they are. This resolves O-08.

### D-019: RBFS `max_memory` refined (2026-12-21)
`max_memory` is the peak, over the run, of `1 (start) + Σ len(successor lists)` across the recursion stack. Every stored city record is counted once. This refines D-014, which counted cities on the current path twice (once as themselves and once as their parent's successor).

### D-018: `path_minutes` in distance mode assumes Normal traffic (2026-12-21)
Distance-mode results report minutes under `Scenario.NORMAL`. Time mode uses the selected scenario.

### D-017 — Runtime: median of 5 repeats (2026-12-21)
In experiments, each search runs 5 times, and `runtime_ms` is the median. (Was O-11.)

### D-016 — Experiments use ordered pairs, both directions (2026-12-21)
870 pairs (30 × 29). A→B and B→A are separate rows, because GBFS isn't symmetric. Direction differences are a report point. (Was O-10.)

### D-015 — RBFS trace: expansions plus backtracks (2026-12-21)
The trace gets one step per expansion and one step per backtrack, with a note like `"Backtrack: f_limit=42.1"`. Internal calls and limit updates without an expansion are not logged. (Was O-09.)

### D-014 — RBFS `max_memory` = stack nodes plus their stored successors (2026-12-21)
At each moment, memory is the sum over all recursion levels of (1 for the node + the length of its successor list). `max_memory` is the peak of that sum. This matches R&N's "linear space" meaning and is comparable with frontier + explored for the other algorithms. (Was O-03.)

### D-013 — Tie-breaking by city `id` (2026-12-21)
- GBFS priority: `(h, id)`.
- A\* priority: `(f, h, id)`.
- RBFS successor ordering: `(f, id)`.
- BFS: neighbours are generated in `id` order.

Uses the ASCII ids, not the display names with diacritics. Deterministic. (Was O-02; overrides spec §6.3 "by city name".)

### D-012 — Working pace is per-prompt (2026-12-21)
No fixed "stop after every phase" rule. Each prompt decides the scope: if it asks for one phase, stop after it; if it asks for several, continue. Always run tests and update `docs/` at the end of whatever was done.

### D-011 — Report is the main grading artifact (2026-12-21)
The professor grades mostly the **report**. Prioritise: correct experiment results, clear charts and tables, and strong analysis over UI polish.

### D-010 — Claude does most of the work, including the report (2026-12-21)
Claude is the main assistant on code **and** the report (overrides spec §14, "not built by Claude Code"). The author reviews, verifies data and commits.

### D-009 — Report format: Word `.docx` (2026-12-21)
The final report is a `.docx` file. Experiments must output what it needs: PNG charts and tables (CSV, plus tables easy to drop into Word).

### D-008 — Report in Albanian; report charts in Albanian, all else English (2026-12-21)
- The `.docx` report is written in **Albanian**.
- Charts and tables made **for the report** (experiment PNGs, report tables) use **Albanian** labels.
- Everything not part of the report stays **English**: app UI, in-app Plotly charts, CLI output, CSV column names, README, code.
- Implementation: keep chart and table labels in one translation dict in `experiments.py` (or a small `labels` module), so the language is a single switch.

### D-007 — Run locally first; Streamlit Cloud is optional (2026-12-21)
The primary target is a local, offline demo. Deploying to Streamlit Community Cloud happens only if time is left. Keep a `requirements.txt` exported so the deploy stays possible.

### D-006 — Whole project in English (2026-12-21)
Overrides the spec's Albanian requirement (exception: the report and its charts, D-008). UI labels, trace notes, explanation box and README are in **English**. City display names keep their real spelling with diacritics (Prishtinë, Kaçanik), because they are proper names. Spec labels translate to: Start, Destination, Algorithm, All, Optimize by, Distance (km), Travel time (min), Traffic: No traffic / Normal / Rush hour, Close roads, Search, Step.

### D-005 — Tooling: uv + ruff + pyrefly (2026-12-21)
- `uv` manages the env and dependencies (`pyproject.toml` + `uv.lock`). **Python 3.13** is pinned via `.python-version` (`requires-python >=3.13`), matching the author's skeleton.
- **src layout:** the code is the package `src/kosovo_route_finder/`, built with `uv_build` and installed editable by `uv sync`. Imports look like `from kosovo_route_finder.graph import ...`, and modules run as `python -m kosovo_route_finder.<module>`.
- `requirements.txt` is generated with `uv export`, for the spec and for Streamlit Cloud.
- `ruff` for lint and format, `pyrefly` for type checking. Both are dev dependencies.

### D-004 — Code lives in subfolder `kosovo-route-finder/` (2026-12-21, revised)
The repo root holds `docs/`, `CLAUDE.md` and (later) the report. The app lives in `kosovo-route-finder/`, which the author created with `uv init --package`. This replaces the earlier choice of `gbfs-route-search/`: the author's own skeleton wins.

### D-003 — Git: Claude never commits (2026-12-21)
Claude Code must not run `git commit`, amend, push or tag. The author commits. When asked, Claude may:
- read the changes and group them
- stage only a named group
- draft commit messages in **gitmoji** style

**Why:** the author keeps control of history.

### D-002 — `docs/` is the project memory (2026-12-21)
All state, plans, decisions and details live in `docs/`. Update after every session or phase. See `docs/README.md`.

### D-001 — Spec is the requirements baseline (2026-12-21)
`docs/Kosovo-route-finder-spec.md` defines scope. Deviations get logged here.

## Open (need author's call)

| ID   | Question                                                                                                        | Proposal                                                                 | Blocks       |
| ---- | --------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------ | ------------ |
| O-07 | Which city pairs go into `road_pairs.json`: the spec's 47 as-is, or add or remove some (R7 routing, Prishtinë–Pejë via Kijevë, North Mitrovicë/Zveçan)? The tool's "not directly connected" flags will inform this. | Start from the spec's 47; review after the first tool run | data final |
| O-05 | Border geojson source: geoBoundaries or Natural Earth?                                                          | geoBoundaries ADM0 simplified; loader tolerates a missing file           | Phase 4      |

## Notes for the report (not decisions, but worth explaining)

- The GBFS route is identical across **all** modes and scenarios. Time-mode `h` equals distance-mode `h` times a constant, so the GBFS expansion order never changes. This is expected, not a bug.
