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
uv sync                                             # .venv (Python 3.13) + all groups
uv run streamlit run app.py                         # the app
uv run python -m kosovo_route_finder.experiments    # batch comparison -> results/ (CSV, PNG)
uv run pytest                                       # all tests
uv run pytest tests/test_algorithms.py              # one file
uv run pytest tests/test_algorithms.py::test_x      # one test
uv run pytest -k rbfs                               # by keyword
uv run pytest -m story                              # report-story data checks (deselected by default)
uv run pytest --cov                                 # with coverage
uv run ruff check . && uv run ruff format .         # lint + format
uv run pyrefly check                                # type check
uv export --no-hashes --no-default-groups -o requirements.txt  # runtime deps only (Streamlit Cloud)
```

## Architecture (planned, spec §3–§6)

The repo root holds `docs/`, `CLAUDE.md` and the report (`.docx`, D-009). The app lives in `kosovo-route-finder/` with a **src layout**: the spec §3 `src/` modules become the package `src/kosovo_route_finder/` (e.g. `kosovo_route_finder.graph`). `data/`, `tests/` and `tools/` sit next to `src/`. The planned module list is in `docs/IMPLEMENTATION.md`.

- `app.py` is UI only and holds **no algorithm logic**. It caches data loading with `st.cache_data` and keeps search results in `st.session_state`, so moving the step slider never re-runs searches. Searches re-run only on **Search** or when an input changes.
- `graph.py` loads `data/cities.json` and `data/roads.json` into a plain adjacency dict (networkx is at most a container).
  - Closures and traffic produce a **new graph view per search**; there is no global mutable state.
  - Loading fills `km: null` with `round(haversine * 1.25, 1)` and logs a warning.
  - Loading asserts `km >= haversine` for every road, because heuristic admissibility depends on it.
- **Cost modes:**
  - distance: cost = `km`
  - time: cost = `km / speed(type) * traffic_factor * 60`
- **Config:** speeds (110/80/60), traffic factors (1.0/1.4/2.0), the rush-hour big-city list and per-algorithm colors are each defined in one place (`traffic.py` and a constants module). The same algorithm color is used everywhere: map paths and charts.
- **Heuristics** (`heuristics.py`):
  - distance mode: `h = haversine(n, goal)`
  - time mode: `h = haversine / MAX_SPEED * 60`
  - Both must stay admissible, and tests check every (node, goal) pair against Dijkstra.
- **Algorithms** (`algorithms/`) are all **hand-written**; networkx search functions are forbidden.
  - Common signature: `search(graph, start, goal, cost_fn, h_fn) -> SearchResult`, registered in `ALGORITHMS` in `algorithms/__init__.py`.
  - BFS: goal test on generation.
  - GBFS: priority on h only, ignores g.
  - A\*: lazy deletion, goal test on expansion.
  - RBFS: follows R&N Fig. 3.26 exactly; avoids cycles by not generating nodes already on the current path; counts every expansion, repeats included.
- **`SearchResult` / `TraceStep`** (`result.py`) carry the metrics plus an ordered trace that drives the map slider. `path_km` and `path_minutes` are always both filled. Trace `note` strings are in English.
- GBFS returning the same route regardless of traffic or mode is **expected**, not a bug.

## Conventions

- **The whole project is in English** (D-006, overrides the spec's Albanian UI and README). Only the city display names keep their Albanian spelling with diacritics (Prishtinë, Kaçanik).
- **Exception, the report (D-008):** the `.docx` report is in **Albanian**, and so are the charts and tables generated for it by `experiments.py`. In-app charts, CSV columns and CLI output stay in English. Keep the report labels in one translation dict.
- The app must work **offline**: Plotly `go.Scatter` with x = lon and y = lat, no map tiles, no Folium or OSMnx.
- Use type hints and short docstrings. Results must be deterministic: ties break by city `id` (D-013).
- Work in the spec's phases (§12). Each prompt sets the scope (D-012). At the end of it, run tests, ruff and pyrefly, update `docs/`, then summarise what was done and what's next.
- The report is what gets graded most (D-011). Experiments must produce report-ready PNGs and tables, and Claude drafts the `.docx` report (D-010).
