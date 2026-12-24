# Phase 4 plan: basic UI

_Status: **done 2026-12-22** (all 10 steps; build choices in D-041). Planned 2026-12-22 after 3 review cycles (log at the end). Decisions: D-006, D-018, D-031, D-039, D-040._

## 1. Goal and scope
**What it is:** the first runnable app: `uv run streamlit run app.py` from `kosovo-route-finder/`. Pick two cities, an algorithm, a cost mode, traffic and closed roads, press **Search**, and see the route on an offline map with its numbers.

**In scope:**
- sidebar inputs
- the map: border, roads (traffic colours in time mode), closed roads, cities, start/goal, the route
- results for **one** algorithm
- no-path and limit messages
- unit tests and `AppTest` smoke tests

**Out of scope (Phase 5):** "All" comparison, step slider, explored/frontier/current colouring, g/h/f hover, comparison table, bar charts, explanation box. Phase 4's interfaces are shaped so Phase 5 adds these **without rewrites** (§4).

**Fixed rules:**
- English UI (D-006); city names keep diacritics.
- Offline: `go.Scatter` only, no tiles.
- `app.py` is UI only and calls only `search.run_search` (spec §3).
- Deterministic output.

## 2. Files
| File | New/edit | Role |
| - | - | - |
| `data/kosovo_border.geojson` | new (one download) | Kosovo outline, geoBoundaries ADM0 simplified |
| `src/kosovo_route_finder/config.py` | edit | `ALGORITHM_COLORS`, `TRAFFIC_COLORS`, `NO_TRAFFIC_COLOR` (shared with the Phase 6 charts) |
| `src/kosovo_route_finder/mapdata.py` | new | load road shapes and the border, both tolerant of missing files; `road_shape` fallback |
| `src/kosovo_route_finder/display.py` | new | pure text helpers: city order, road labels, route text, hop rows, metrics, status messages |
| `src/kosovo_route_finder/viz.py` | new | `build_map(...) -> go.Figure`; no Streamlit import |
| `app.py` | new | Streamlit page: widgets, session state, caching, layout |
| `.streamlit/config.toml` | new | usage stats off, light theme |
| `tests/test_mapdata.py`, `test_display.py`, `test_viz.py`, `test_app.py` | new | unit + `AppTest` tests |
| `pyproject.toml` | edit | pyrefly `project-includes` + `"app.py"` |

**Why three small modules:** `display` and `viz` are pure, so their tests run in milliseconds without Streamlit, and they reach 100 % coverage. `app.py` stays a thin script that `AppTest` drives end to end. Phase 5 extends them instead of rewriting.

**Reused, not rewritten:**
- `graph.load_network`, `RoadNetwork.roads` / `roads_by_pair` / `cities`
- `search.run_search`
- `traffic.traffic_level` and `traffic.edge_minutes`
- `config.DATA_DIR`, `config.RBFS_MAX_EXPANSIONS`, `config.DISTANCE_MODE_MINUTES_SCENARIO`
- the `enums`
- `tests/conftest.py` `network` fixture

## 3. Steps (in order; after each step run `uv run pytest`, ruff and pyrefly)

### Step 1: Border file (online once; approved in D-039) ✅ done 2026-12-22
_Result: 28 KB, 1 Polygon, 994 points, all 30 cities inside; licence is **CC BY-SA 2.0** (OSM data), not CC BY 4.0 as first planned. Details in `DATA.md`._

- **What:** Kosovo's outline, drawn as a thin grey line under everything.
- **How (one-off command, not a new tool):**
  1. Stdlib `urllib`, generic User-Agent `kosovo-route-finder/0.1 (university course project)`, no personal data. `GET https://www.geoboundaries.org/api/current/gbOpen/XKX/ADM0/` → JSON metadata.
  2. Download its `simplifiedGeometryGeojson` URL.
  3. Check it is a `FeatureCollection` whose geometry is a `Polygon` or `MultiPolygon` inside the Kosovo bounding box from `test_data` (lat 41.8–43.3, lon 20.0–21.8).
  4. Save it as `data/kosovo_border.geojson`. If it is > 200 KB, round to 4 dp (≈ 10 m) first.
  5. Record in `DATA.md`: the source URL, the download date, the licence (it turned out to be CC BY-SA 2.0, from OpenStreetMap data) and the file size.
- **If it fails:** the app works without the file (Step 3); retry later.

### Step 2: Shared colours (`config.py`) ✅ done 2026-12-22
_Result: the four constants are in `config.py`. The test went into a new `tests/test_config.py` (`test_viz.py` doesn't exist yet); it also checks that the algorithm colours are distinct and all are hex._

- `ALGORITHM_COLORS: Mapping[str, str]` = GBFS `#d62728` (red), A\* `#1f77b4` (blue), RBFS `#9467bd` (purple; now `#7b2cbf`, D-044), BFS `#2ca02c` (green). One colour per algorithm everywhere: map now, experiments charts later (spec §7.2).
- `TRAFFIC_COLORS: Mapping[TrafficLevel, str]` = low `#2ca02c`, medium `#ff7f0e`, high `#d62728`; `NO_TRAFFIC_COLOR = "#9e9e9e"`; `CLOSED_COLOR = "#d62728"`.
- Wrap them in `MappingProxyType`, like the other config maps.
- **Test** (`test_viz.py`): the keys equal `ALGORITHMS` and `TrafficLevel`.

### Step 3: `mapdata.py` ✅ done 2026-12-22
_Result: `mapdata.py` (also exports `Shape`, `GEOMETRY_FILE`, `BORDER_FILE`); `data_dir` is `Path | None` like `load_network`. 16 tests in `tests/test_mapdata.py`, including a bad layout for each file and a 1-point shape falling back to a straight line. The real files: 57 shapes = every road id; 1 closed ring._

- `Point = tuple[float, float]`, as `(lon, lat)` like the data.
- `load_road_geometry(data_dir: Path = DATA_DIR) -> Mapping[str, tuple[Point, ...]]`: reads `road_geometry.json`. A missing or invalid file → empty mapping + one `logging` warning.
- `load_border(data_dir: Path = DATA_DIR) -> tuple[tuple[Point, ...], ...]`: the outer ring of each polygon (Polygon or MultiPolygon; holes are ignored, Kosovo has none). A missing or invalid file → `()` + one warning.
- `road_shape(road: Road, geometry, cities) -> tuple[Point, ...]`: the road's stored shape, or the straight line between its two cities when its id has no shape (a missing or stale geometry file).
- **Tests:** a missing file for each loader; Polygon and MultiPolygon samples written to `tmp_path`; invalid JSON; the fallback line; the real files (57 shapes, ≥ 1 ring once Step 1 is done; skip the ring check while the file is absent).

### Step 4: `display.py` (pure text, no Streamlit) ✅ done 2026-12-22
_Result: all functions below, plus some additions for a thinner `app.py`:_
- _`MODE_LABELS` / `SCENARIO_LABELS` for the radios_
- _`minutes_label(mode)`_
- _`query_caption(...)`, e.g. "A\* · Travel time (min) · Rush hour · 1 road closed"_
- _`fold()`, shared by the sorts_

_Change: `hop_rows` gives From, To, Road (the ref), Type, km and Minutes, not the full label, which would repeat From/To. 22 tests in `tests/test_display.py`; the limit message is tested on a result relabelled `limit` (it only reads the status), which saves the 0.6 s cap run._

- `city_order(cities) -> list[str]`: ids sorted by name with diacritics folded (NFD, combining marks dropped, case-folded), so "Ç…" sorts with "C".
- `road_label(road, cities) -> str`: `"Ferizaj – Kaçanik (N2, 19.5 km)"`; with no ref, `"Ferizaj – Kaçanik (19.5 km)"`. It uses the road's own from/to order. The real labels are unique (checked); a test guards this.
- `closure_options(network) -> list[str]`: road ids sorted by label.
- `route_text(result, cities) -> str`: `"Prishtinë → Suharekë → Prizren"`.
- `hop_rows(result, network) -> list[dict]`: one row per road on the route: from, to, road (label), km, minutes. Minutes use `traffic.edge_minutes` with the result's scenario in time mode, or `DISTANCE_MODE_MINUTES_SCENARIO` in distance mode (D-018). **Test:** the rows sum to `path_km` / `path_minutes`.
- `metric_values(result) -> dict[str, str]`:
  - Distance: km (1 dp)
  - Time: minutes (1 dp)
  - Cities expanded: the count, plus "(n re-expanded)" when n > 0
  - Max memory: a count
  - Runtime: ms (2 dp)
  - In distance mode the minutes label reads "Travel time (normal traffic)", because the minutes always assume Normal there (D-018) and the traffic input is disabled.
- `status_message(result, cities) -> str | None` (always shown as a warning):
  - `found` → `None`.
  - `no_path` → "No route between Prishtinë and Prizren with the closed roads."
  - `limit` → f"RBFS stopped at its limit of {RBFS_MAX_EXPANSIONS:,} expansions without a route. RBFS can't prove that no route exists; A\* or BFS can." (D-031)
- **Tests:** every function and branch, using the `network` fixture and small results from `run_search`.

### Step 5: `viz.py`: `build_map` ✅ done 2026-12-22
_Result: as planned; the signature uses `mapdata.Shape`. Measured on the real data: 9 traces, about 4,700 points, about 65 ms per build (Plotly checks its inputs; still far below a rerun's budget, so no figure cache). Additions:_
- _`uirevision="map"` keeps the user's zoom and pan when the app reruns_
- _a white outline on the start/goal markers_
- _unknown ids in `closed` are ignored_
- _with every road closed, the hover layer is left out_

_The 15 tests in `tests/test_viz.py` read `fig.to_dict()`, because pyrefly can't type Plotly's attribute access. They include the parallel-road case (Drenas–Malishevë draws only the road it used) and the case with no geometry or border._

- **Signature (Phase-5-ready; no mutable defaults):**
  ```python
  def build_map(network: RoadNetwork, geometry: Mapping[str, tuple[Point, ...]],
                border: Sequence[Sequence[Point]], *, mode: CostMode, scenario: Scenario,
                closed: Collection[str] = (), routes: Mapping[str, SearchResult] | None = None,
                start: str | None = None, goal: str | None = None) -> go.Figure
  ```
  Phase 4 passes 0 or 1 route. Phase 5 passes up to 4 and adds a `step` keyword for the explored/frontier layers.
- **Traces, bottom to top.** Lines are batched: one trace per style, with `None` between lines, so about 10 traces whatever the road count.
  1. **Border:** grey `#bdbdbd` width 1, `hoverinfo="skip"`, not in the legend.
  2. **Open roads**, as one trace per colour group:
     - distance mode or no traffic → one grey trace, "Roads"
     - time mode → one trace per level present ("Low traffic", "Medium traffic", "High traffic"), with `traffic.traffic_level(road.base_traffic, road.endpoints, scenario)`
     - width 2
  3. **Road hover:** one invisible-marker trace at each open road's shape midpoint, with hover = `road_label` (+ traffic level in time mode). Line traces only hover at vertices, so midpoints give one clean hover per road.
  4. **Closed roads:** red dashed, width 2, "Closed".
  5. **Routes:** for each `(name, result)` with `result.found`, one line through `road_shape` of every id in `result.path_roads` (the chosen parallel road only). Colour `ALGORITHM_COLORS[name]`, width 6, name e.g. "GBFS route".
  6. **Cities:** size-8 markers + name text (`textposition="top center"`), hover = name, not in the legend.
  7. **Start and goal:** size-16 markers, start = circle, goal = star, both dark (`#212121`), with legend entries "Start" and "Destination".
- **Layout:**
  - x = lon, y = lat; `yaxis.scaleanchor="x"`, `scaleratio = 1 / cos(radians(42.6)) ≈ 1.36`, so a km is the same on both axes (a ratio of 1 would squash the map)
  - axes, grid and zero lines hidden; `margin=0`; `height=650`; legend top-left on a white box; `dragmode="pan"`; white plot background
- **Tests** (inspect the figure dict; no rendering):
  - the expected trace names and the scale ratio
  - distance mode → a single road trace
  - rush hour → a Prishtinë road in the next traffic level up
  - a closed road id only in "Closed"
  - the route's x/y equal the concatenated shapes of `path_roads`
  - start/goal markers at those cities' coordinates
  - an empty border or geometry still builds (straight lines)
  - `routes=None` draws no route

### Step 6: `app.py` (thin Streamlit script) ✅ done 2026-12-22
_Result: `app.py` as planned. The query is a `Query` NamedTuple; the cache key is still plain strings plus a tuple. Changes:_
- _`ALGORITHMS` is ordered BFS-first, so `display.ALGORITHM_ORDER` (GBFS, A\*, RBFS, BFS) sets the radio order, with a test._
- _`plotly_chart(theme=None)`, so Streamlit's theme doesn't recolour the map. No width argument: `width="stretch"` is the 1.68 default._
- _The cards show for every searched result, with "–" when there is no route._
- _The pyrefly include of `app.py` (planned for step 7) was done here._

_Checked with an `AppTest` smoke run (search, cards, stale note) and a short headless server run (page 200, health ok, no deprecation warnings). **Found:** at start-up Streamlit looks up the machine's public IP online ("External URL") → step 7 adds `server.address = "localhost"`._

1. **Page:** `st.set_page_config(page_title="Kosovo Route Finder", layout="wide")`; title "Kosovo Route Finder: GBFS, A\*, RBFS, BFS".
2. **Cached static data:** `@st.cache_resource` functions for `load_network()`, `load_road_geometry()` and `load_border()`. They are immutable objects, so the app shares them and copies nothing. `cache_data` would pickle a `MappingProxyType`, which fails.
3. **Cached search:**
   ```python
   @st.cache_resource(max_entries=256)
   def cached_search(algorithm, start, goal, mode, scenario, closed: tuple[str, ...]) -> SearchResult
   ```
   - It calls `run_search(network(), ...)`. The arguments are plain strings plus a sorted tuple, so Streamlit's hasher handles them.
   - `cache_resource`, because `SearchResult` is immutable and may hold up to 5,000 trace steps; `cache_data` would unpickle a copy on every rerun.
4. **Sidebar widgets** (each with a `key`):
   - Start: `selectbox("Start", city_order)`, `format_func=name`, default Prishtinë.
   - Destination: `selectbox`, the same options, default Prizren. The options don't change with the start (changing options under a keyed widget is fragile). Instead, start == destination → `st.sidebar.error("Pick two different cities.")` and Search disabled.
   - Algorithm: `radio`, GBFS, A\*, RBFS, BFS (GBFS first: the project's main algorithm).
   - Optimise by: `radio`, "Distance (km)" / "Travel time (min)" → `CostMode`.
   - Traffic: `radio`, "No traffic" / "Normal" / "Rush hour" → `Scenario`, `disabled` when the mode is distance.
   - Close roads: `multiselect(options=closure_options, format_func=road_label)`.
   - `button("Search", type="primary", disabled=start == goal)`.
5. **Query and Search flow (D-040: button only):**
   - `current = (algorithm, start, goal, mode, scenario, tuple(sorted(closed)))`, where the scenario becomes `DISTANCE_MODE_MINUTES_SCENARIO` in distance mode, so the hidden traffic choice never changes the query (D-018).
   - On Search → `st.session_state["query"] = current`.
   - `query = st.session_state.get("query")`. If set → `result = cached_search(*query)` inside `st.spinner("Searching…")`; the RBFS limit case takes about 0.6 s.
   - `query and current != query` → `st.info("Inputs changed: press Search to update the result.")`.
6. **Main area:** everything from the **query** (what the result belongs to). Before the first Search, use the current inputs and no route.
   - `st.plotly_chart(build_map(..., mode=q.mode, scenario=q.scenario, closed=q.closed, routes={algo: result}, start=q.start, goal=q.goal), config={"displayModeBar": False, "scrollZoom": True})`. Use the width argument that Streamlit 1.68 doesn't deprecate; check its warnings at the first run.
   - `status_message` → `st.warning(text)`.
   - When found:
     - `st.markdown` the route text
     - `st.columns(5)` with `st.metric`: Distance, Travel time, Cities expanded, Max memory, Runtime
     - `st.dataframe(hop_rows(...), hide_index=True)`
   - Caption under the result: the query in words, e.g. "GBFS · Distance · Normal traffic · 1 road closed".
7. **Footer caption:** "Roads © OpenStreetMap contributors (via OSRM). Border: geoBoundaries / © OpenStreetMap contributors (CC BY-SA 2.0)."

### Step 7: `.streamlit/config.toml` + pyproject ✅ done 2026-12-22
_Result: `kosovo-route-finder/.streamlit/config.toml` with the 4 settings below; `streamlit config show` confirms them. The server now prints only `http://localhost:8501` and makes no public-IP lookup. The pyproject include was already done at step 6. **Phase 7 note:** check `server.address` on Streamlit Cloud before deploying._

- `[browser] gatherUsageStats = false`: Streamlit otherwise sends usage statistics, which goes against the offline demo and privacy.
- `[server] runOnSave = false`, `address = "localhost"` (found at step 6: stops the online public-IP lookup at start-up, and keeps the app local); `[theme] base = "light"`.
- pyproject: pyrefly `project-includes` adds `"app.py"`. ruff already covers every file.
- Coverage stays on `kosovo_route_finder` + `tools` at 100 %; `app.py` is glue, checked by `AppTest`.

### Step 8: `tests/test_app.py` (`streamlit.testing.v1.AppTest`) ✅ done 2026-12-22
_Result: all 7 cases pass in about 3 s, not the 15 s budgeted. The slowest is the RBFS limit case (0.65 s)._
- _The map is checked directly: `at.get("plotly_chart")` finds it, so the softened check wasn't needed._
- _Extra checks: GBFS is the default; the route text and the hop table appear; Search clears the stale note and updates the cards; a no-route result shows "–" and no table; the caption follows the rush-hour search._
- _`default_timeout=30`, which leaves headroom on a slow machine._

- Fixture: `AppTest.from_file(str(PROJECT / "app.py"), default_timeout=15)`, then `.run()`.
- Widgets are found by key (`at.selectbox(key="start")`, …); road ids come from `network.roads_by_pair`, never hard-coded (D-036 lesson).
- Cases:
  1. **Starts clean:** no exception, no metrics, and the sidebar has all 7 inputs.
  2. **Search works:** Prishtinë → Prizren, GBFS → Search → no exception; the Distance metric equals `run_search(...)`'s `path_km` formatted.
  3. **Stale note:** change the destination after a search → the "Inputs changed" info; the metrics still show the old result.
  4. **Same city:** start = destination → the sidebar error, and Search is disabled.
  5. **No route:** close every road of the Dragash pair, Dragash → Prishtinë, A\* → the "No route" warning.
  6. **RBFS limit:** cut off Leposaviq, Prishtinë → Leposaviq, RBFS → the "limit" warning.
  7. **Traffic disabled:** distance mode → the traffic radio is `disabled`; time mode → enabled.
- The map element: check that one `plotly_chart` element exists, if `AppTest` exposes it; otherwise rely on "no exception" (the figure itself is tested in `test_viz`).

### Step 9: Manual run (the author's demo checklist) ✅ done 2026-12-22
_Result: the author checked the app by hand; it works as expected._

`uv run streamlit run app.py`, then open http://localhost:8501:
- [ ] Prishtinë → Prizren with each algorithm, in both modes
- [ ] time mode: Normal vs Rush hour (road colours and the route change)
- [ ] close one Ferizaj–Kaçanik road, then both
- [ ] cut off Dragash ("No route") and Leposaviq with RBFS ("limit")
- [ ] zoom and pan; hover a road and a city
- [ ] works with Wi-Fi off

### Final verification before step 10 (2026-12-22)
1. **Test suite:** 341 tests pass with warnings treated as errors; the 21 story tests pass; coverage is 100 % (branches too).
   - Every test file passes when run on its own.
   - The suite passes in 3 shuffled orders, so no test depends on another.
2. **Static checks:** ruff and pyrefly are clean. An extra ruff run with the bugbear, security, pylint, RUF, PERF, SIM, PT, TRY and other sets found no real bug (details below).
3. **Property-based fuzzing** (Hypothesis, scratch only, not added to the repo): about 6,000 random queries, each a random algorithm, pair, mode, scenario and up to 45 closed roads.
   - Every result is valid.
   - Found ⇔ reachable by Dijkstra; `limit` only for RBFS on an unreachable goal.
   - A\* is optimal, BFS uses the fewest roads, no route uses a closed road.
   - The display helpers agree with the result, and the map has one hover point per open road.
4. **App fuzzing** (`AppTest`, 80 random sessions, about 400 screens): no exception. On every screen:
   - the cards equal a fresh `run_search` of the last query
   - the "Inputs changed" note shows exactly when the inputs differ from it
   - the warning shows exactly when no route was found
5. **Other checks:** the map builds the same every time; there is no network code in `src/` or `app.py`.

**Fixed:**
- `build_map` drew an empty "… route" legend entry when start == goal (found, 0 roads). It now skips routes with no roads; a test was added. The app never searches start == goal, but Phase 5's "All" might.
- `app.py` used an `assert` (removed by `python -O`) → an explicit `if`.
- `test_display` tolerance + `1e-9`: the fuzz hit the exact rounding limit, where floating-point noise could make it flaky.

**Known and accepted:**
- The hop table rounds each road to 0.1, so its sum can differ from the total card by up to 0.05 per road. Example: Gjilan → Obiliq in time mode, 36.15 + 10.05 = 46.2, shown as 36.2 + 10.1.
- What the extra ruff rules flagged, all intended: en dashes in the labels, the fixed-https `urlopen` in the OSRM tool, and boolean parameters in private helpers.

### Step 10: Finish ✅ done 2026-12-22
_Result: all checks green (below); the docs are updated (STATUS, PLAN, DECISIONS D-041, CLAUDE.md, this file). DATA.md got the border source at step 1._

- Run `uv run pytest`, `uv run pytest -m story`, `uv run pytest --cov` (100 %), `ruff check`, `ruff format --check` and `pyrefly check`.
- Update the docs:
  - STATUS: phase 4 done, test count
  - PLAN: next is Phase 5
  - DECISIONS: any new choice
  - DATA: the border source
  - CLAUDE.md: `uv run streamlit run app.py` moves into Commands; `mapdata`/`display`/`viz` go into Architecture
  - this file: mark the steps done
- Then the author: "read the git changes and group them".

## 4. Interfaces Phase 5 builds on
- `build_map(routes=…)` already draws several routes in fixed colours. Phase 5 adds `step: TraceStep | None` for the explored (grey), frontier (yellow outline) and current (orange) layers, plus g/h/f in the city hover.
- `cached_search` gets a twin `cached_run_all` (the same cache pattern) for "All".
- `display` gets the comparison table, the bar-chart data and the explanation text.

## 5. Risks
- **AppTest time:** measured at step 8, the 7 cases add about 3 s. The RBFS-limit case is the slowest (about 0.6 s search).
- **Streamlit 1.68 API drift:** use only basic, stable APIs; fix any deprecation warning seen at the first run.
- **The border API changes or is down:** the app works without the file; DATA.md says how to get it later.

## 6. Review log
- **v1 → v2 (correctness):**
  - `routes={}` mutable default → `None`.
  - A `Query` dataclass as the cache key → plain arguments.
  - Destination options that change with the start (fragile keyed widget) → fixed options + error + disabled Search.
  - "Cut X off from Y" guessed the side → a neutral "no route between X and Y".
  - `hop_rows` needed a view the app doesn't hold → `network` + `edge_minutes`, tested against the result totals.
  - The limit text hard-coded 200,000 → `RBFS_MAX_EXPANSIONS`.
- **v2 → v3 (robustness, UX):**
  - Map and cards could mix old and new inputs → everything is drawn from the stored query.
  - Search disabled for start == goal.
  - Plotly lines don't hover per road → midpoint hover markers.
  - A stale or missing geometry file → straight-line fallback per road.
  - Attribution for OSM (ODbL) and geoBoundaries (CC BY-SA 2.0, corrected at step 1).
  - Streamlit telemetry off.
  - The `AppTest` chart check is softened (element support is uncertain).
  - The distance-mode minutes label says "normal traffic" (D-018).
  - `status_message` simplified to `str | None`.
- **v3 → v4 (efficiency):**
  - Search cache `cache_data` → `cache_resource`: no unpickling of up to 5,000 trace steps per rerun, which matters for the Phase 5 slider.
  - Batched traces (about 10 instead of 57+).
  - Static data loaded once via `cache_resource`.
  - Pure modules → fast unit tests.
  - Figure caching considered and rejected: about 4,700 points build in about 65 ms (measured at step 5), and caching would add invalidation bugs.
