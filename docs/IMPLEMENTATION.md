# Implementation plan: Python core (algorithms + results)

_Status: approved 2026-12-21 (v4 after 3 review cycles). **All steps done 2026-12-22.** Step 2b's tool is built; only its online run is left, for the author. Scope: everything except the Streamlit app and experiments._

## Context
This plan builds the non-UI core of the GBFS route finder: data, graph, costs, traffic, heuristics, the 4 hand-written algorithms (BFS, GBFS, A\*, RBFS), `SearchResult` with its trace, and the tests. The Streamlit app (`app.py`, `viz.py`) and `experiments.py` come later. The core must serve both of them without changes. It covers spec phases 1–3 (§4–§6, §9) and decisions D-004 to D-017 in `docs/DECISIONS.md`. The report is graded most (D-011), so the plan also checks early that the data actually produces the comparisons the report needs.

## Layout (inside `kosovo-route-finder/`, src layout: D-004, D-005)
```
pyproject.toml  .python-version (3.13)  uv.lock
data/cities.json  data/road_pairs.json  data/roads.json  data/road_geometry.json  data/roads_review.md
data/raw/osrm/       # cached OSRM responses (tool input cache)
tools/fetch_roads.py # one-time, online OSRM fetch (stdlib urllib); never imported by the package (DATA.md)
src/kosovo_route_finder/config.py        # ALL constants: SPEEDS, TRAFFIC_FACTORS, BIG_CITIES, PLACEHOLDER_FACTOR,
                     #   RBFS_MAX_EXPANSIONS, MAX_TRACE_STEPS
src/kosovo_route_finder/enums.py         # StrEnums: RoadType, TrafficLevel, CostMode, Scenario, Status, Event
src/kosovo_route_finder/geo.py           # haversine_km
src/kosovo_route_finder/graph.py         # City, Road, RoadNetwork, build_network, load_network, SearchGraph, make_view
src/kosovo_route_finder/traffic.py       # traffic_level, traffic_factor, edge_minutes
src/kosovo_route_finder/heuristics.py    # make_heuristic
src/kosovo_route_finder/result.py        # TraceStep, SearchResult (+ to_row() for later pandas/CSV)
src/kosovo_route_finder/algorithms/__init__.py   # ALGORITHMS = {"BFS", "GBFS", "A*", "RBFS"}
src/kosovo_route_finder/algorithms/_common.py    # reconstruct_path, path_metrics, Tracer, MemoryMeter, timer
src/kosovo_route_finder/algorithms/{bfs,gbfs,astar,rbfs}.py
src/kosovo_route_finder/search.py        # facade: run_search(...), used by tests now and by the app/experiments later
tests/reference.py   # Dijkstra + unit-cost BFS oracle (test-only, not a 5th algorithm)
tests/toy.py         # in-memory toy graphs
tests/conftest.py    # fixtures: network, all 4 configs, all ordered pairs
tests/test_{geo,graph,traffic,heuristics,bfs,gbfs,astar,rbfs,search,story}.py
```
- **The algorithm core imports the stdlib only.** All dependencies and the tool config are already in `pyproject.toml` (D-025).
- `data/` sits next to `src/`. The loader finds it via a `data_dir` argument, which defaults to the project root (`Path(__file__).parents[2] / "data"`, valid for the editable install).
- **pyproject:** see D-025.

## Key interfaces
- **Network building:** `build_network(cities, roads) -> RoadNetwork` is pure, so the toy graphs reuse it. `load_network(data_dir)` reads the JSON and calls it.
  - Problems raise `ValueError`, never `assert`, since asserts are stripped under `-O`: unknown city, duplicate road **id**, more than 3 roads per pair, self loop, bad enum, `km < haversine`. Parallel roads between the same pair are allowed (D-022).
  - Placeholder km = `ceil(hav * PLACEHOLDER_FACTOR * 10) / 10`. Using ceil guarantees `km >= hav`. These roads get `km_is_placeholder=True`, and loading logs **one** summary warning.
  - Everything is immutable: frozen slotted dataclasses, tuples, `MappingProxyType`.
- **Search view:** `make_view(network, mode, scenario, closed: frozenset[str]) -> SearchGraph` returns a new view, and the base network is never mutated.
  - **Collapses parallel roads** per pair to the cheapest open road under the mode and scenario; ties break by road id (D-023). `road_between(u,v)` gives the chosen road id.
  - `neighbors(u)` returns neighbours sorted by id.
  - `km`, `minutes` and `cost` are precomputed per edge.
  - An unknown closed road id → `ValueError`.
- **Heuristic:** `make_heuristic(network, goal, mode) -> Callable[[str], float]` precomputes a dict for that goal.
  - distance mode: haversine
  - time mode: `hav / MAX_SPEED * 60`, with `MAX_SPEED = max(SPEEDS.values())`
- **Algorithms:** `search(graph, start, goal, cost_fn, h_fn, *, record_trace=True) -> SearchResult`. This is the spec signature plus a keyword-only flag, so experiments can time searches without the cost of tracing.
- **Facade:** `run_search(network, algorithm, start, goal, mode, scenario, closed=frozenset(), *, record_trace=True) -> SearchResult`.
  - It validates the ids, builds the view, cost function and heuristic, then dispatches through `ALGORITHMS`.
  - In distance mode, `path_minutes` always uses `Scenario.NORMAL` (Q1).

## Result model
- **`TraceStep`:**
  - `step`, `event` (`expand | backtrack | goal`), `current`
  - `frontier`: ordered by priority, then id
  - `explored`: in expansion order
  - `f`, `g`, `h`: `None` where unused
  - `note` in English: `"Expand Ferizaj (h=32.4)"`, `"Backtrack: best f=51.2 > f_limit=48.0"`, `"Goal reached: Prizren"`
- **`SearchResult`:** all spec §6.1 fields, plus:
  - `path_roads: list[str]`: the road ids used between consecutive cities (D-023)
  - `status` (`found | no_path | limit`)
  - `trace_truncated: bool`. The trace stops after `MAX_TRACE_STEPS` (5,000), but the counters keep running.
- **Invariants, tested for every algorithm:**
  - `re_expansions == nodes_expanded - unique_nodes_expanded`
  - the number of `expand` events equals `nodes_expanded` (when the trace isn't truncated)
  - when found, the last event is `goal`
  - `path_cost`, `path_km` and `path_minutes` match a recomputation from the edges

## Algorithm rules
| | Frontier | Goal test | Tie-break (D-013) | `max_memory` |
|-|-|-|-|-|
| BFS | FIFO + reached set | on generation; start==goal checked first | neighbours in id order | peak of distinct frontier + explored |
| GBFS | heap `(h, id)`; skip if already reached (h is fixed, so no updates are needed) | on expansion | `(h, id)` | same |
| A\* | heap `(f, h, id)` + best-g map; lazy deletion (a stale pop is not an expansion) | on expansion | `(f, h, id)` | same: distinct nodes, not heap length |
| RBFS | recursive, R&N Fig. 3.26; never generates a node already on the current path | on entering a call | successors sorted by `(f, id)` | peak of `1 + Σ len(successor lists)` over the stack (Q2) |

- **start == goal:** path `[start]`, cost 0, 0 expansions, one `goal` trace step.
- **RBFS fixes beyond the R&N pseudocode:**
  - If `best.f == ∞`, return failure. Otherwise the root, with `f_limit = ∞`, loops forever when there is no path.
  - Stop with `status="limit"` at `RBFS_MAX_EXPANSIONS`. When the goal is unreachable, RBFS enumerates every simple path. Step 7 measures this and sets the cap (start at 200,000).
  - Recursion depth is at most the number of cities. Check it against `sys.getrecursionlimit()`; never change the limit globally.

## Steps (test each piece as it is built)
0. ~~Save this plan to `docs/IMPLEMENTATION.md`; record Q1/Q2.~~ Done 2026-12-21.
1. ~~**Scaffold**~~ Done 2026-12-21: the author ran `uv init --package`, and Claude added the deps and the tool config (D-025). The placeholder `main()` and `[project.scripts]` were removed (D-026), and `tests/test_package.py` was added as a smoke test. ruff, the format check, pyrefly, pytest and coverage all pass.
2. ~~**Data:**~~ Done 2026-12-21. The three files were generated straight from the spec tables (no hand transcription): 30 cities, 47 pairs, 47 placeholder roads. `tests/test_data.py` checks the raw JSON: shape, unique ids, references, enums, Kosovo bounding box, at most 3 roads per pair, pairs ↔ roads coverage, connectivity.
   - `cities.json` from spec §4.1 (D-020).
   - `road_pairs.json` from the spec's 47 pairs, with their `base_traffic`.
   - An initial `roads.json` with one placeholder road per pair (`-1`, `source: placeholder`), so the code works before the tool runs.
2b. **`tools/fetch_roads.py`** Built and tested offline 2026-12-22 (D-035; the rules changed, see there). **The online run (`--fetch`) is still to do; the author runs it.** (D-021, D-022; see `DATA.md`):
   - one OSRM query per pair with up to 3 alternatives, a disk cache and 1 request per second
   - filters: through-another-city, overlap/km-difference, the cap of 3
   - road type taken from the road ref
   - writes `roads.json`, `road_geometry.json` and `roads_review.md`
   - unit tests for the filters run on saved sample responses, never the network
   - **Run it only after the author approves going online.** Then the author reviews `roads_review.md` and sets the alternatives' `base_traffic` (D-024).
3. ~~**config, enums, geo, graph**~~ Done 2026-12-21, plus `traffic.py` + `test_traffic` (pulled in from step 4; D-027). 69 tests, 100% coverage. Planned checks:
   - every road references existing cities; road ids are unique; at most 3 roads per pair
   - the parallel-road collapse picks the cheapest road, changes with the scenario, and respects closures per road id
   - the graph is connected; `km >= hav`; placeholder roads are flagged
   - closing a road produces a new view and leaves the base untouched; unknown ids are rejected
4. ~~**heuristics, `tests/reference.py`**~~ Done 2026-12-21 (D-028): `heuristics.py`, `tests/reference.py`, `tests/conftest.py`, `test_heuristics.py`, and `test_reference.py` (oracle vs networkx). 94 tests, 100% coverage. Planned checks:
   - the heuristic is **admissible** for every (node, goal) in all 4 configs, against Dijkstra
   - the heuristic is **consistent** on every edge (A\* with an explored set needs this)
   - `h(goal) == 0`
5. ~~**result + `_common`:**~~ Done 2026-12-21 (D-029): `result.py`, `algorithms/__init__.py` (docstring only; the registry comes in step 6), `algorithms/_common.py` (`ExpansionCounter`, `MemoryMeter`, `Tracer`, `Stopwatch`, note helpers, `reconstruct_path`, `path_metrics`, `build_result`, `check_endpoints`) and `tests/test_common.py`. 113 tests, 100% coverage. Planned: `Tracer` (a no-op when `record_trace=False`, honours the cap) and `MemoryMeter`.
6. ~~**BFS, GBFS, A\***~~ Done 2026-12-21 (D-030): `bfs.py`, `gbfs.py`, `astar.py`, the `ALGORITHMS` registry with a `SearchFn` protocol, `tests/checks.py`, `test_bfs`, `test_gbfs`, `test_astar`. Planned checks:
   - BFS uses the minimum number of edges (oracle)
   - GBFS returns a valid path and is non-optimal on the toy graph
   - **GBFS gives the same route in all 4 configs**, a documented property
   - A\* cost equals Dijkstra's on all 870 pairs in all 4 configs
   - BFS, GBFS and A\* have `re_expansions == 0`
7. ~~**RBFS + `test_rbfs`**~~ Done 2026-12-21 (D-030, D-031): `rbfs.py`, `test_rbfs`. The spike measured the cap, and 200,000 is kept. 146 tests in 2.7 s. Planned checks:
   - cost equals Dijkstra's on all pairs and configs
   - `re_expansions > 0` on the toy graph
   - the no-path case terminates
   - a spike that measures the worst no-path expansion count and sets `RBFS_MAX_EXPANSIONS`
8. ~~**Facade + `test_search`**~~ Done 2026-12-22 (D-032): `search.py` (`run_search`, `run_all`) and `tests/test_search.py`. 233 tests in 4.5 s, 100% coverage. Parametrised over `ALGORITHMS`:
   - start == goal
   - closures that cut off a city give `found=False` for all algorithms
   - identical input gives an identical result (path + trace)
   - bad ids raise `ValueError`
   - the invariants listed above
9. ~~**`test_story`**~~ Done 2026-12-22 (D-033): `tests/test_story.py`, 21 checks in 2.6 s, all passing on placeholder km. Also checks GBFS expands fewer cities than A\* on average, and RBFS uses less memory than A\* on at least 1 pair. Checks that the real data tells the report's story:
   - GBFS is non-optimal on at least 1 pair
   - rush hour changes A\*'s route (city sequence or road) but not GBFS's city sequence on at least 1 pair
   - RBFS re-expands nodes on at least 1 pair
   - BFS's km is greater than A\*'s on at least 1 pair

   If a check fails with placeholder km, it's a data issue for O-07/O-08; record it in `docs/`.
10. ~~**Docs:**~~ Done 2026-12-22 (D-034 collects the design choices). Update `docs/STATUS.md`, `PLAN.md` and `DECISIONS.md` (new decisions: `config.py`/`enums.py`, the `status` field, `record_trace`, the RBFS fixes, the GBFS goal-test timing, Q1/Q2), and the commands in `CLAUDE.md`.

Bulk tests (all pairs × configs) run with `record_trace=False`. Target: the whole suite finishes in under 30 s.

## Verification
Run from `kosovo-route-finder/`:
- `uv run pytest`
- `uv run pytest -m story`
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pyrefly check`

All must pass. A manual smoke test: `uv run python -c "from kosovo_route_finder.search import run_search ..."` for Prishtinë→Prizren in each config, printing the path, km, minutes and expansions.

## Review log
- **v1 → v2:**
  - Costs and heuristics now come before the algorithms.
  - Interfaces are defined.
  - `ValueError` replaces `assert`.
  - `build_network` is pure, so toy graphs can use it.
  - A facade keeps logic out of the app.
  - A consistency test was added.
  - Ceil rounding for placeholder km.
  - The core is stdlib-only.
- **v2 → v3:**
  - Fixed the RBFS ∞ = ∞ infinite loop.
  - Added an expansion cap and a `status` field.
  - Fixed the D-014 double count.
  - Memory counts distinct nodes, not heap entries.
  - The `record_trace` flag keeps tracing out of the timings.
  - Goal-test timing is defined per algorithm.
  - Added a `goal` trace event.
  - The heuristic is precomputed.
  - Placeholder warnings are summarised in one message.
- **v3 → v4:**
  - A trace cap stops a huge RBFS trace from eating memory.
  - The RBFS cap is measured, not guessed.
  - Each algorithm is tested as it is built, so the oracle moved earlier.
  - Bulk tests run without tracing.
  - Explicit invariants.
  - Added the GBFS route-invariance test.
  - Added the **story check**, so the data's suitability for the report shows up early.
  - StrEnums, `to_row()` and the `conftest.py` fixtures.

## Data update (2026-12-21, after approval)
The road data model was extended after the plan was approved: real km from OSRM, up to 3 parallel roads per pair, deduplication, and a collapse to the cheapest road per search. See `DATA.md` and D-020 to D-024. Steps 2, 2b and 3, the interfaces and the result model above already include it.

## Resolved questions (recorded as D-018, D-019)
- **Q1:** In distance mode, `path_minutes` assumes **Normal** traffic. In time mode it uses the selected scenario.
- **Q2:** RBFS `max_memory` = peak of `1 (start) + Σ len(successor lists)` over the stack. This refines D-014 so no city is counted twice.
