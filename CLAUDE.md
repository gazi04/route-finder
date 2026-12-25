# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Kosovo Route Finder: a university AI course project (UKZ Gjilan, deadline 2027-01-15). It is a Python Streamlit app that finds routes between about 30 Kosovo cities on a graph of main roads. **Greedy Best-First Search (GBFS)** is the main algorithm, compared against A\*, RBFS and BFS. The app shows each algorithm's search step by step. The full requirements are in `docs/Kosovo-route-finder-spec.md`.

## docs/ is the project memory (read first, update last)

- **Start of session:** read `docs/STATUS.md`, `docs/PLAN.md`, `docs/DECISIONS.md` and, when coding the core, `docs/IMPLEMENTATION.md` (the approved step-by-step plan). Read the relevant spec section before touching that area.
- **End of a session or phase:** update `STATUS.md` (state, phase table, test status) and `PLAN.md` (next step).
- **Decisions:** log every choice made with the author, and every deviation from the spec, in `DECISIONS.md`. A decision there overrides the spec. Unresolved items go in its "Open" table; don't silently pick one.
- Use absolute dates.

## Git rules

- **Never commit.** No `git commit`, `--amend`, `push`, `tag`, `rebase` or `reset` that rewrites history. The author commits.
- Allowed only when asked:
  - "read the git changes and group them": inspect `git status` / `git diff`, then propose numbered groups of related changes (files or hunks plus a one-line purpose each). Do not stage anything.
  - "stage group N": stage only that group's paths or hunks (`git add <paths>`; for partial files, `git add -p` is interactive and unsupported, so use `git apply --cached` with a filtered patch). Then show `git diff --cached --stat`.
  - "write a commit message": use **gitmoji** style, `<emoji> <type-ish summary>`, with the subject ≤ 72 chars and an optional body explaining why. Examples: `✨ Add GBFS search with trace steps`, `✅ Add heuristic admissibility tests`, `🐛 Fix RBFS backed-up f-value`, `📝 Update project status`, `🍱 Add cities and roads data`. Base it on the staged diff (`git diff --cached`). Output the message text only; don't run the commit.

## Commands

Run all commands from `kosovo-route-finder/` (the uv project, D-004). The tool config is in its `pyproject.toml` (D-025).

```bash
uv sync                                             # .venv (Python 3.13) + dev and report groups
uv run pytest                                       # all tests (~1.5 min; `story` marker deselected)
uv run pytest tests/test_rbfs.py                    # one file
uv run pytest tests/test_rbfs.py::test_dead_end_returns_no_path   # one test
uv run pytest -k "astar and trap"                   # by keyword
uv run pytest -m story                              # report-story data checks (~8 s, all 870 pairs × 4 configs)
uv run pytest --cov                                 # with branch coverage
uv run streamlit run app.py                         # the app → http://localhost:8501 (local only, D-041)
uv run ruff check . && uv run ruff format .         # lint + format
uv run pyrefly check                                # type check (src + tests)
uv export --locked --no-hashes --no-default-groups -o requirements.txt  # after any change to uv.lock (D-048)
uv run python tools/fetch_roads.py                  # rebuild roads.json from the OSRM cache (offline)
uv run python tools/fetch_roads.py --fetch          # ONLINE: fetch missing pairs; only with the author's OK
```

`uv run python -m kosovo_route_finder.experiments` (Phase 6, ~18 s) writes `results/`: CSV files, plus Albanian charts, maps and `tables.docx` in `results/report/` (`--no-report`: CSV only). The OSRM tool is built (D-035) and has been run: `roads.json` holds 57 real roads (D-036, D-037).

## Architecture (spec §3–§6, `docs/IMPLEMENTATION.md`)

The repo root holds a short `README.md` (GitHub's front page; the full guide is `kosovo-route-finder/README.md`), `docs/`, `CLAUDE.md` and (later) the `.docx` report. The code is the package `kosovo-route-finder/src/kosovo_route_finder/` (src layout, editable install). `data/` and `tests/` sit next to `src/`. The core (`IMPLEMENTATION.md` steps 1–10, all but the OSRM tool 2b) is built; D-034 collects its design choices. The UI is built too: basic (Phase 4, `docs/PHASE4_UI.md`, D-039–D-041) and full (Phase 5, `docs/PHASE5_UI.md`, D-042–D-044). The experiments are built too (Phase 6, `docs/PHASE6_EXPERIMENTS.md`, D-045–D-047); their findings are in `docs/RESULTS.md`.

**Data → network → view → search.** This is the flow that spans several modules:

1. **`graph.build_network(cities, roads)`** (or `load_network()`, which reads `data/*.json`) validates the data into an immutable `RoadNetwork`.
   - Problems raise `ValueError`: unknown city, duplicate road id, more than 3 roads per pair, bad enum, `km < haversine`.
   - Missing km becomes `ceil(haversine × 1.25 × 10) / 10`, with **one** summary warning. Since the OSRM run there are none (57 roads, 10 of them parallel alternatives).
   - Up to 3 **parallel roads** per city pair are allowed, with ids `<from>-<to>-<n>` (D-022).
2. **`graph.make_view(network, mode, scenario, closed)`** builds a new `SearchGraph` for one search. It drops closed road ids, prices every road with `traffic.edge_minutes`, and **collapses parallel roads to the cheapest one** in the active mode (D-023). The algorithms only ever see this simple graph: `neighbors()` sorted by id, and `cost`/`km`/`minutes`/`road_between` per edge. In distance mode, minutes always assume Normal traffic (D-018).
3. **`heuristics.make_heuristic(cities, goal, mode)`** returns a precomputed h:
   - distance mode: haversine
   - time mode: haversine / 110 × 60

   It is proven **admissible and consistent** on the real data in all 4 configs.
4. **`algorithms.ALGORITHMS[name](graph, start, goal, cost_fn, h_fn, *, record_trace=True)`** returns a `SearchResult`. `tests/checks.run()` shows the wiring (`cost_fn=view.cost`).
5. **`search.run_search(network, algorithm, start, goal, mode, scenario, closed, *, record_trace=True)`** is the facade the app and experiments call: it validates (all bad input → `ValueError`), builds the view and h, and dispatches. `mode`/`scenario` accept enum or string. `run_all(...)` runs every algorithm on one view (D-032).

- **Constants** (speeds, traffic factors, big cities, caps) all live in `config.py`. String enums (mode, scenario, status, event, …) are in `enums.py`, and their values match the JSON.
- **Algorithms** are hand-written (networkx is forbidden in `src/`). Each one uses `algorithms/_common.py`, so metrics are measured the same way everywhere: `ExpansionCounter`, `MemoryMeter`, `Tracer`, `Stopwatch`, the note helpers and `build_result`.
  - BFS: goal test on generation.
  - GBFS: heap `(h, id)`, ignores g.
  - A\*: heap `(f, h, id, g)`, best-g map, lazy deletion, goal test on expansion.
  - RBFS: R&N Fig. 3.26, with cycle check on the current path. **Two fixes beyond the book:**
    - `best.f == ∞` returns failure; otherwise it loops forever when there is no path.
    - `RBFS_MAX_EXPANSIONS` (200,000), because with no path it enumerates every simple path, which is exponential. Hitting the cap gives `status = limit`, not `no_path` (D-031).
- **`SearchResult`** (`result.py`) is frozen and uses tuples.
  - `found` and `re_expansions` are derived from the other fields.
  - When no path is found, `path` is empty and the costs are `math.inf`.
  - `status` is `found`, `no_path` or `limit`.
  - The trace stops after 5,000 steps (`trace_truncated`), but the counters keep running.
  - `record_trace=False` is for timing.
- **UI (Phases 4–5)**: `app.py` (next to `src/`) is a thin Streamlit script that calls only `search.run_search`. It uses `st.cache_resource` for the data and for every search (`cached_search`), since the objects are immutable and `cache_data` can't pickle a `MappingProxyType`.
  - Results change only when Search is pressed (D-040). Everything shown comes from the stored `session_state["query"]`, so the map and the numbers always match; changed inputs show an "Inputs changed" note.
  - **"All"** (`display.ALL`) is a UI choice, never a key in `ALGORITHMS`. `results_for` turns it into four `cached_search` calls, so it shares the cache with single searches.
  - **Step replay:** `map_with_replay` is an `st.fragment`, so a step reruns only the map and its controls. A new result opens on its last recorded step. A 1-step trace has no slider (`st.slider` raises when min == max).
  - **Map zoom (D-043):** `mapview.py` draws the map with its own `st.components.v2` component, because `st.plotly_chart` remounts and loses the zoom whenever the figure changes. Keep the map on `route_map`, and call `load_plotly()` outside the fragment. The tests don't run its JavaScript: check the zoom in a browser after changing it or upgrading Streamlit or Plotly.
  - The pure helpers have no Streamlit import:
    - `mapdata.py`: road shapes and the border; a missing file → empty + a warning; `road_shape` falls back to a straight line
    - `display.py`: labels, `ALGORITHM_ORDER` (GBFS first), hop rows, metric cards, status messages, `step_text` and `city_info` (hover)
    - `viz.build_map(...)`: batched `go.Scatter` traces; `scaleratio = 1/cos(42.6°)`; several `routes` get nested widths, because A\* and RBFS take the same roads; `step` adds the explored, frontier and current layers
    - `viz.build_charts(results)`: three bar panels (cities expanded, max memory, route cost); runtime is left out, because it includes recording the trace
    - `compare.py`: table rows, table style and the "What this shows" sentences. A\*'s cost is the optimal reference. Escape `*` before `st.markdown`
  - The colours are in `config.py`.
- **Experiments (Phase 6)**: `experiments.py` runs all pairs × 4 configs on one shared view per config (`search.run_on_view`), so timings are fair. Its summary functions are pure (table in, table out).
  - `pick_cases` chooses the 5 example cases by rule, never by name.
  - `report_labels.py` holds every Albanian text and `number()` (decimal comma). After a label change, rerun the experiments and look at the charts and `tables.docx`: longer names may no longer fit. `report_charts.py` (matplotlib `Figure`, no `pyplot`) and `report_tables.py` (python-docx) only draw what the tables hold. The app must not import these.
  - `results/` is tracked in git. A rerun changes only runtimes, unless data or code changed; then update `docs/RESULTS.md` too.
- **Expected, not bugs:**
  - GBFS gives the same route in every mode and scenario, because time h = distance h × a constant.
  - RBFS re-expands cities heavily in time mode: up to about 11,000 expansions vs about 27 for A\*.

**Tests** (`tests/`, imported as plain modules because pyrefly's `search-path` includes `tests`):
- `reference.py`: the oracle (Dijkstra, hop-count BFS) and `ALL_CONFIGS`. It is itself checked against networkx.
- `conftest.py`: the session `network` fixture and the 870 `ordered_pairs`.
- `toy.py`: small graphs (`parallel_roads_network`, `gbfs_trap_network`).
- `checks.py`: `run()`, `assert_valid_result` and `assert_valid_trace`, which every algorithm must pass.
- `test_search.py`: facade + cross-algorithm behaviour (start == goal, cut-off cities, closures, determinism, bad input).
- `test_story.py` (marker `story`): data checks that the report's claims hold on the real data; a failure is a data issue to log in `docs/`, not a test to bend.
- `test_fetch_roads.py` + `osrm_samples.py`: the OSRM tool on responses built in code; opener, sleep and clock are injected, so tests never touch the network.

- `test_mapdata.py`, `test_display.py`, `test_viz.py`, `test_compare.py`: the UI helpers; figures are checked on `fig.to_dict()`, because pyrefly can't type Plotly attributes.
- `test_experiments.py`, `test_report_labels.py`, `test_report_charts.py`, `test_report_tables.py`: the experiments on a few pairs, and the report files checked against the tables they show.
- `test_requirements.py`: `requirements.txt` matches `uv.lock`.
- `test_app.py`: `AppTest` smoke tests driving `app.py` by widget key; road ids come from `roads_by_pair`. `app.py` is not in coverage; these tests check it.

Bulk tests (all pairs × 4 configs) run with `record_trace=False`.

## Conventions

- **The whole project is in English** (D-006, overrides the spec's Albanian UI and README). Only the city display names keep their Albanian spelling with diacritics (Prishtinë, Kaçanik).
- **Exception, the report (D-008):** the `.docx` report is in **Albanian**, and so are the charts and tables generated for it by `experiments.py`. In-app charts, CSV columns and CLI output stay in English. Keep the report labels in one translation dict.
- The app must work **offline**: Plotly `go.Scatter` with x = lon and y = lat, no map tiles, no Folium or OSMnx.
- Use type hints and short docstrings. Results must be deterministic: ties break by city `id` (D-013).
- Work in the spec's phases (§12). Each prompt sets the scope (D-012). At the end of it, run tests, ruff and pyrefly, update `docs/`, then summarise what was done and what's next.
- The report is what gets graded most (D-011). Experiments must produce report-ready PNGs and tables, and Claude drafts the `.docx` report (D-010).
