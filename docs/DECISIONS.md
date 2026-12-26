# Decisions

Newest first. Format: decision, why, date. Decisions here override the spec.

## Decided

### D-054: Lists of figures and tables in the report (author, 2026-12-25)
- The report has a list of figures and a list of tables after the contents, on pages iii and iv. Algorithms and code are not listed.

### D-053: Chapters 2 to 6 and the abstract written in one go (author's goal, 2026-12-25)
- The author asked Claude to write all remaining chapters and to check them, instead of approving each subchapter first (changes D-050 for this step). The author still reviews the text.
- **Running example in chapter 2:** Malishevë → Prizren by distance. It is tiny, GBFS misses the best route (48.3 against 43.5 km), and RBFS re-expands a city.
- **Three new figures** are drawn by `docs/report-figures/draw_figures.py` from the project's data: example graph, network map, architecture.
- **Sources are renumbered** in order of first citation. All 14 are cited.
- **Speeds and traffic levels are called assumptions of the model** in the report, not legal limits or measurements.

### D-052: Chapter 1 written, lectures as sources (author, 2026-12-25)
- The extended draft of chapter 1 is approved and is in `Raporti.docx`. It replaces the shorter one of D-050.
- **The course lectures are cited as sources** (#4 and #5 so far). The syllabus lists them as extra literature. Key claims also cite the textbook.
- **Viti → Gjakovë** is the example in 1.1: 122.5 km and 137 min, against 126.9 km and 100 min (normal traffic). Prishtinë → Klinë, GBFS's worst case, is kept for chapter 5.
- Cover: faculty and professor filled in from the syllabus. The student's name is still a placeholder.

### D-051: A whole route is *shteg*, never *itinerar* (author, 2026-12-25)
- *Shteg* (*shtegu*, plural *shtigje*) is a whole route from start to destination; *rrugë* stays one road between two neighbouring cities. The author rejected *itinerar* as wrong. It replaces the word everywhere in the report, the charts and the tables.
- Changed in `report_labels.py`; `extra_cost.png`, `non_optimal.png` and `tables.docx` were redrawn from the saved CSV files, so the measured runtimes are unchanged.
- Also approved for the report: *degë* (edge), *nyje* (node), *zgjeron* (expands).

### D-050: Chapter 1 of the report, terms and way of working (author, 2026-12-25)
- **"Straight-line distance" is *distanca në vijë ajrore***, not *distanca ajrore* (no results on Albanian Wikipedia; *vijë ajrore* has 24). At first mention, add *distanca në vijë të drejtë* and the English term.
- The opening paragraph and the content of 1.1 to 1.3 are approved as drafted in the chat. The subchapters are written into `Raporti.docx` one by one, each only after the author agrees.

### D-049: Report outline approved (author, 2026-12-24)
- The seven chapters and their subchapters in `REPORT_OUTLINE.md` are approved.
- The author has no UKZ rules yet (template, page limit, citation style, number of sources). Claude proposed defaults until then: A4, Times New Roman 12, line spacing 1.5, IEEE citations. They may change.
- **Writing order (author):** chapters 1 to 6 in order, then the abstract, which stands at the front of the report. Claude had suggested starting with chapters 3 and 4.

### D-048: Phase 7 (polish) choices (plan approved by the author, 2026-12-24)
The full plan is in `PHASE7_POLISH.md`. The main choices:
- **Two READMEs:** the full guide is `kosovo-route-finder/README.md`. The repo root has a short one, because GitHub would otherwise show `docs/README.md` first.
- **`requirements.txt` is for pip users and the spec.** Streamlit Cloud reads `uv.lock` first (corrects D-007). `test_requirements.py` fails when the export is outdated.
- **No package upgrades** before the deadline: the map zoom (D-043) would need a new browser check.
- **Screenshots** in `kosovo-route-finder/screenshots/` show Prishtinë → Klinë by distance, GBFS's worst case. They can also be used in the report.

### D-047: Albanian names of the configurations (author, 2026-12-23)
- *Sipas distancës*; *Sipas kohës, pa trafik*; *Sipas kohës, trafik normal*; *Sipas kohës, trafik i rënduar* (rush hour). Used in all report charts, maps and tables, from `CONFIG_LABELS` in `report_labels.py`.
- The rush-hour example is called *Trafiku i rënduar ndryshon shtegun e A\** (word changed by D-051).
- **Why:** the first version, *Koha, orë e pikut*, was unclear: *koha* alone can also mean "weather". *Koha e udhëtimit, orët e pikut* was tried and replaced by the author. *Distanca* became *Sipas distancës* to match (closes O-13).
- **For the report:** *trafik i rënduar* means "heavy traffic" and names no time of day, so the text must say once that it stands for rush hour (*orët e pikut*).
- The app, the CSV files and the docs keep the English "rush hour" (D-006).

### D-046: Phase 6 (experiments) design (plan approved by the author, 2026-12-23)
The full plan is in `PHASE6_EXPERIMENTS.md`. The main choices:
- **Timing on a shared view:** one view per configuration and 5 runs in a row (D-017), not `run_all`. `run_all` builds a view per call, which made BFS look about 50% slower, because it runs first on cold data.
- **Runtimes sit in their own summary file**, so a rerun leaves the other summaries unchanged. The report compares medians and ratios, not absolute speed.
- **Averages are named:** RBFS with mean and median (168 vs 23 in rush hour); GBFS's extra cost over all pairs and over the non-optimal ones (6.9% vs 18.6% by distance).
- **Example cases are picked by rule** with a fixed tie rule. The BFS case needs strictly fewer roads than A\* (stricter than spec §8), because the largest gap comes only from an unlucky tie-break. A fifth case shows when GBFS is useful.
- **Output:** English CSV files; Albanian PNG charts, maps and a Word file with the tables (D-008, D-009).

### D-045: The road network is final: 47 city pairs (author, 2026-12-23)
- No pairs are added (closes O-07). **Why:** the experiments freeze the report's numbers, and the current data already shows every point the report makes (D-038).

### D-044: RBFS is drawn in a darker purple (author, 2026-12-23)
- RBFS changes from `#9467bd` to **`#7b2cbf`** everywhere (map, charts, and the Phase 6 report charts). This resolves O-12.
- **Why:** A palette validator found the old purple too close to A\*'s blue: ΔE 1.7 for colour-blind viewers (target ≥ 8) and 14.2 in normal vision (minimum 15). On the map these two routes always share the same roads. The new pair scores 7.9 for colour-blind viewers (just under the target, much better than before) and 19.4 in normal vision.
- **Known limit:** GBFS red and BFS green stay hard to tell apart for red-green colour-blind viewers (ΔE 3.9). The table and the charts name every algorithm.

### D-043: The map is its own component, so the zoom stays (author's request, 2026-12-23)
- The author found that zooming in and pressing Next lost the zoom. `st.plotly_chart` can't avoid this (D-042), so `mapview.route_map` draws the map with a small `st.components.v2` component and updates it in place with `Plotly.react`.
- **Offline:** the script is the `plotly.min.js` inside the installed `plotly` package (about 5 MB), sent by `load_plotly()` outside the replay fragment, so steps don't resend it.
- **Zoom rule:** `uirevision` is `<start>-<goal>`, and the script copies the zoomed ranges into the next figure while it stays the same (Plotly's own rule proved unreliable, step 8). A double click shows the whole country. The zoom stays across steps, algorithms and modes, and resets when other cities are searched.
- **Rejected:** Plotly `frames` with Plotly's own slider: it needs a limit on long RBFS traces and can't be tested with `AppTest`.
- The JavaScript isn't covered by the test suite, only by the browser check. Re-check the zoom after upgrading Streamlit or Plotly.

### D-042: Phase 5 (full UI) design (plan approved by the author, 2026-12-23)
The full plan is in `PHASE5_UI.md`. The main choices:
- **Replay:** the map and its controls sit in one `st.fragment`, with a slider and First / Previous / Next / Last buttons. A new search opens on its last recorded step. No autoplay.
- **"All":** four cached single searches, not a separate `cached_run_all` (changes the Phase 4 plan), so "All" and single searches share the cache. Routes are drawn with nested widths, because A\* and RBFS always take the same roads.
- **Hover:** g/h/f are a city's last *recorded* values; a city without any shows only h (BFS: none). The algorithms and `TraceStep` don't change.
- **Comparison:** A\*'s cost is the optimal reference. Bar charts use a linear axis with value labels. Runtime is in the table but not charted, because it includes recording the trace.
- **Corrects D-041:** `uirevision` doesn't keep zoom and pan when the figure changes. Streamlit 1.68 hashes the figure into the chart's id and reads a new figure only on remount (confirmed in Brave, 2026-12-23: zoom resets, the map blinks for about 60 ms). Solved in D-043.

### D-041: Phase 4 build choices and changes from the plan (Claude, 2026-12-22)
- **Border licence:** the geoBoundaries file is OSM data under **CC BY-SA 2.0**, not CC BY 4.0. The footer credits "geoBoundaries / © OpenStreetMap contributors (CC BY-SA 2.0)".
- **Algorithm order:** the registry `ALGORITHMS` is ordered BFS-first, so `display.ALGORITHM_ORDER` (GBFS, A\*, RBFS, BFS) sets the UI order; GBFS is the default as the main algorithm.
- **Local only:** `server.address = "localhost"` in `.streamlit/config.toml`. Without it, Streamlit looks up the public IP online at start-up. Usage stats are also off. Re-check before a Streamlit Cloud deploy.
- **Map:**
  - `plotly_chart(theme=None)`, so Streamlit's theme doesn't recolour the map
  - `uirevision` keeps zoom and pan across reruns _(not when the figure changes: D-042; replaced by D-043)_
  - routes with no roads (start == goal) aren't drawn
  - no figure cache (about 65 ms a build)
- **Hop table:** columns From, To, Road (ref), Type, km, Minutes, not the full road label. Each road is rounded to 0.1, so the column sum can differ from the total card slightly (accepted).
- **Tests:** figures are checked on `fig.to_dict()`, because pyrefly can't type Plotly attributes. `app.py` is kept out of coverage and checked by `AppTest` instead.

### D-040: Results update only when Search is pressed (author, 2026-12-22)
- Spec §7.3 says searches re-run "when Search is pressed or an input changes", which contradicts having a Search button. The author chose **button only**: changing an input doesn't re-run anything; a note says "Inputs changed: press Search to update the result", and the map and cards keep showing the last searched query.
- **Why:** predictable in a live demo; nothing jumps while inputs are still being chosen.
- Searches are cached per query (`st.cache_resource`), so reruns, e.g. the Phase 5 slider, never repeat a search. The full plan is in `PHASE4_UI.md`.

### D-039: Phase 4 (basic UI) choices (author, 2026-12-22)
- **Border outline (resolves O-05):** geoBoundaries ADM0, simplified, downloaded **once** into `data/kosovo_border.geojson` (the author approved this one download). The app reads only the local file and still draws the map if it is missing.
- **Roads drawn with their real shapes** from `data/road_geometry.json`, so the 10 parallel roads look different and the map looks like Kosovo. A road without a shape falls back to a straight line between its cities.
- **Closure list labels** name the road as well as the pair: `Ferizaj – Kaçanik (N2, 19.5 km)`. Plain `Ferizaj – Kaçanik` would be ambiguous for pairs with 2 roads.
- **UI smoke tests** with Streamlit's `AppTest`: the app starts, a search runs, and a closure that cuts a city off shows the "no route" message.
- **Small defaults (Claude's call):** the destination list excludes the start city; results are kept in `st.session_state`, so only **Search** or a changed input re-runs a search (spec §7.3); RBFS `limit` is worded "search limit reached", not "no route" (D-031).

### D-038: Road data accepted as it is (author, 2026-12-22)
- The OSRM road data (D-036, D-037) is final for the project. A road that doesn't match the real one exactly (km a bit off, type or ref not what a local would expect) is fine: the project grades the algorithms' comparison, not the map.
- What must hold is checked automatically and passes: `km >= haversine` on every road (admissible h), a connected graph, and the story checks.
- **Optional, not required:** the Google Maps spot-check, and setting `base_traffic` for the 10 alternatives (D-024). Without the latter, rush hour never switches between parallel roads; rush-hour route changes between cities (108 pairs) already carry the story.
- **For the report:** one sentence on the data source and its limits (OpenStreetMap via OSRM, measured between city centres, simplified traffic model).

### D-037: A motorway passing a town is not "through" it (author, 2026-12-22)
- The via-city filter now ignores the parts of a route on R6/R7 (or marked motorway). Only ordinary roads within 2 km of another city drop a route. It uses each OSRM step's own shape; a response without step shapes falls back to the whole route.
- **Why:** the author decided to keep Prishtinë–Ferizaj (R6 skirts Lipjan at 1.6 km) and Prishtinë–Suharekë (R7 skirts Fushë Kosovë at 1.5 km), and to apply the same rule everywhere. A motorway that bypasses a town is a separate, faster road, not a copy of the local roads through it.
- **Effect on the data (rebuilt offline from the cache):** 57 roads (10 alternatives): 29 main, 19 regional, 9 highway. The two flags are gone. One road was added: `prishtine-gjilan-2` (69.9 km via R6; typed highway because R6 is its dominant ref at 45%). Prishtinë–Ferizaj's 2nd route now reaches the overlap check and is dropped there (75% shared). Rahovec–Prizren's 2nd route stays dropped: it passes Suharekë on a town street, not a motorway.

### D-036: Real road data fetched and checked (2026-12-22)
The author ran `tools/fetch_roads.py --fetch`: 47 responses are cached in `data/raw/osrm/`, and `roads.json` now holds **56 OSRM roads** (47 pairs + 9 alternatives, no placeholders). Types: 29 main, 19 regional, 8 highway.
- **Checked:** every km ≥ straight line (×1.03 to ×1.90 for kept roads); refs are real Kosovo numbering (N… national, R1xx/R2xx regional, R6/R7 motorways); a rebuild from the cache is identical; 272 tests and the 21 story checks pass.
- **Two pairs are flagged "not directly connected"** (O-07): Prishtinë–Ferizaj passes 1.6 km from Lipjan, and Prishtinë–Suharekë passes 1.5 km from Fushë Kosovë. Both are motorways (R6, R7) passing the edge of a town, not duplicates of local edges, so they are kept as they are until the author decides.
- **The motorway-class rule never fires:** the demo server sends no `classes` on any step. Highways are found by the R6/R7 ref rule alone. Roads only partly on R6/R7 (e.g. Prishtinë–Lipjan-2, 40% R6) count as highway when R6/R7 is their dominant ref.
- **24 types differ from the spec's hints** (e.g. Gjakovë–Prizren is R107, regional; Ferizaj–Kaçanik's fastest route is the old N2, main). OSM data wins (D-021); the author can override.
- **D-031 re-checked:** the worst connected RBFS case is now 11,136 expansions (Kamenicë→Deçan, time/no traffic, 34 ms), 18× under the cap, so 200,000 stays.
- **Story on real km** (870 pairs per config): GBFS is non-optimal on 288–422 pairs, with avg extra cost 6.5–9.9% and max 85–122%; rush hour changes A\*'s route but not GBFS's on 108 pairs. **No rush-hour switch between parallel roads yet** (0 pairs): every alternative still has its pair's `base_traffic`, which the author sets (D-024).
- Tests that hard-coded the placeholder data were made data-independent: `test_graph` (road count, placeholder warning on a toy network, per-road minutes check) and `test_search` (a cut-off closes every road of the pair; Dragash now has 2 roads).

### D-035: OSRM tool built; dedup and road-type rules changed (step 2b, 2026-12-22)
The plan was reviewed 3 times before coding. The author approved two rule changes:
- **Dedup is overlap only** (replaces D-022's "or km differs > 5%"). An alternative is kept only if it shares ≤ 70% of its length with each kept road. **Why:** with "or", a near copy of a kept road (90% the same, plus a small detour 6% longer) passed as a fake parallel road. A real second road has low overlap anyway, whatever its length.
- **Road type** (replaces D-021's "R → highway"): highway = ≥ 50% motorway-class distance, or dominant ref R6/R7; main = M… or N…; else regional; no refs → spec hint. **Why:** Kosovo's regional roads are numbered R1xx too, so the old rule would have made them highways.

Implementation choices (DATA.md has the details):
- **Offline by default.** `--fetch` is needed to go online, and only missing pairs are fetched. Each response is cached right away, so a failed run resumes. The cache stores the request URL; if a city's coordinates change, that pair counts as missing.
- **`overview=full` geometry.** The via-city check uses point-to-segment distance with a bbox prefilter; overlap matches identical segments (exact, O(n)). The tool simplifies the shape itself for `road_geometry.json`.
- **Every pair keeps a road:** an all-via-city pair keeps its fastest route (flagged, O-07); `NoRoute` keeps the placeholder. OSRM km below the straight line is raised to it (flagged).
- **Author edits live in `data/road_overrides.json`** (`base_traffic`, `type`, `km`, `drop`), applied last, so reruns never lose them. `roads_review.md` is generated; don't edit it.
- **The app's loader (`build_network`) checks the output** before anything is written; files are written atomically.
- Tests (`tests/test_fetch_roads.py`, with responses built in `tests/osrm_samples.py`) never touch the network: the opener, sleep and clock are injected. pyproject adds `tools` to pytest's `pythonpath`, pyrefly, ruff and coverage.
- **Not run online yet:** the author decided to run `--fetch` themselves.

### D-034: Core design choices, collected (step 10, 2026-12-22)
These were made while planning and building the core (steps 1–9, IMPLEMENTATION.md review log). They are spread over the code and earlier decisions; this entry lists them in one place.
- **All constants in `config.py`:** speeds, traffic factors, big cities, the placeholder factor, the 3-roads cap, the distance-mode minutes scenario, `RBFS_MAX_EXPANSIONS`, `MAX_TRACE_STEPS`, the data dir. **Why:** one place to change and to cite in the report; tests and experiments read the same values.
- **String enums in `enums.py`** (`RoadType`, `TrafficLevel`, `RoadSource`, `CostMode`, `Scenario`, `Status`, `Event`). Their values equal the JSON strings, so data loads without mapping and `to_row()` writes plain strings. Bad values raise `ValueError`.
- **`status` field (`found | no_path | limit`)** instead of only `found: bool`. **Why:** RBFS on an unreachable goal stops at its cap without proving anything (D-031); "limit" keeps that apart from a real "no path", and the UI words it as "search limit reached". `found` is derived from it (D-029).
- **`record_trace` keyword flag** on every algorithm and the facade (default True). **Why:** the UI needs the trace; the experiments time searches and bulk tests run all pairs, so they turn it off. Counters, memory and status are the same either way; only `trace` and `trace_truncated` differ.
- **Goal-test timing per algorithm**, as in R&N:

| Algorithm | Goal test | Why |
| - | - | - |
| BFS | on generation (start == goal checked first) | standard BFS; still gives the fewest roads |
| GBFS | on expansion | R&N best-first scheme, same rule as A\*, so their expansion counts compare directly |
| A\* | on expansion | needed for optimality |
| RBFS | on entering a call | R&N Fig. 3.26; the goal itself is never expanded |

  start == goal is the same for all four: path `[start]`, cost 0, 0 expansions, one `goal` trace step (tested in `test_search`).
- **RBFS: two fixes beyond the R&N pseudocode.**
  1. If the best successor's f is ∞, return failure. Without it the root call (f_limit = ∞) loops forever when there is no path, because ∞ > ∞ is false. Tested with a dead-end toy graph (`test_dead_end_returns_no_path`).
  2. The expansion cap (D-031).
  Recursion depth is at most the number of cities; a guard checks it against `sys.getrecursionlimit()` and never raises the limit globally.
- **Q1 and Q2** from the plan review are D-018 (distance-mode minutes assume Normal traffic) and D-019 (RBFS `max_memory`).

### D-033: Story checks (step 9, 2026-12-22)
- `tests/test_story.py` (marker `story`, `pytest -m story`, about 2.6 s) runs all 4 algorithms on all 870 pairs × 4 configs once (module fixture) and checks the plan's four points, plus **two more from the spec §1 table**: GBFS expands fewer cities than A\* on average (the "fast" half of the GBFS story), and RBFS holds less memory than A\* on at least one pair.
- Checks use "on at least one pair" (and an average for GBFS speed), not named pairs, so they survive the real km data. Picking the named example cases is the experiments script's job (spec §8).
- Measured on placeholder km (2026-12-22), every check passes with a wide margin:

| Config | GBFS non-optimal | BFS km > A\* km | RBFS re-expands | RBFS mem < A\* | avg expansions GBFS / A\* / RBFS |
| - | - | - | - | - | - |
| distance | 238 | 295 | 550 | 334 | 3.5 / 5.8 / 19.1 |
| time, no traffic | 304 | 240 | 660 | 519 | 3.5 / 8.0 / 64.1 |
| time, normal | 293 | 240 | 704 | 580 | 3.5 / 8.9 / 92.3 |
| time, rush hour | 375 | 264 | 731 | 632 | 3.5 / 9.9 / 128.0 |

  Rush hour changes A\*'s route (but not GBFS's) on 220 of 870 pairs, e.g. Deçan→Prishtinë moves from via Gjakovë–Rahovec–Malishevë–Suharekë to via Pejë–Klinë–Drenas–Fushë Kosovë.

### D-032: Facade details (step 8, 2026-12-22)
- `search.run_search(network, algorithm, start, goal, mode, scenario, closed=frozenset(), *, record_trace=True)` as planned. `mode` and `scenario` take the enum **or its string value** (`"time"`, `"rush_hour"`), so the UI can pass widget values straight in.
- **All bad input raises `ValueError`**, never `KeyError`: unknown algorithm (names are case-sensitive, `"A*"` not `"astar"`), unknown start or goal city, bad mode or scenario string, unknown closed road id.
- **Added `run_all(...)`** (not in the plan): builds one view and runs every algorithm on it, keys in `ALGORITHMS` order. It serves the UI's "All" comparison and the experiments. Each result equals the one `run_search` gives.
- The facade does **not** pre-check reachability. RBFS on a cut-off goal still runs to its cap (about 0.55 s, `status = limit`); hiding that would hide the report point from D-031. Leaving a cut-off city, RBFS returns `no_path` at once like the others.
- RBFS's trace is truncated at 5,000 steps on some time-mode pairs (e.g. Kamenicë→Deçan) even with fewer than 5,000 expansions, because backtracks are steps too (D-015). The UI must show `trace_truncated`.

### D-031: RBFS cap measured: 200,000 expansions stays (step 7, 2026-12-21)
Measured on the real data with placeholder km and tracing off:
- **Connected pairs** (870 × 4 configs): the median is 7–20 expansions, and the worst is **6,109** (Kamenicë→Deçan, time/rush hour; A\* needs 27), at about 20 ms. All 870 pairs take ≤ 0.5 s per config.
- **No path** (one of the single-link cities cut off): RBFS **never finishes**. At 1,000,000 expansions it has reached all 29 cities but keeps enumerating simple paths. Each expansion costs about 2.7 µs.
- So `RBFS_MAX_EXPANSIONS = 200_000` (about 0.55 s, 33× the worst connected case) returns `status = limit` for no-path searches. This is a report point: RBFS can't *prove* that no path exists in reasonable time, while BFS, GBFS and A\* can.
- Re-check after real km data arrives (re-expansions may grow). _Done 2026-12-22 (D-036): worst case 11,136; the cap stays._
- `rbfs.search` has an extra keyword-only argument `max_expansions` (default: the config value), used by tests.

### D-030: Algorithm implementation details (steps 6–7, 2026-12-21)
- **BFS:** `max_memory` = the size of the reached set (frontier + explored + the goal once generated). No f/g/h in its trace. `cost_fn` and `h_fn` are accepted but unused.
- **GBFS:** goal test on expansion. A city is pushed at most once, since its h never changes. The trace shows h only. Its route is proven identical in all 4 configs on all 870 pairs.
- **A\*:** heap entries `(f, h, city, g)`. A stale entry is skipped when its city is already explored or its g > best_g. Children that are already explored are skipped, which is safe because h is consistent. `max_memory = len(best_g)`. The trace frontier lists only live entries.
- **RBFS:**
  - Recursive, as in the R&N Fig. 3.26 text in the module docstring.
  - **Frontier in the trace** = successors stored on the stack that aren't on the current path, ordered by (f, id), deduplicated.
  - **Expansion** = a call that generates successors. The goal isn't expanded.
  - A **dead end** (no successors) is traced as a backtrack with best f=∞.
- **`Tracer` bug fixed:** `enabled` used to turn False as soon as the trace was full. Algorithms only add steps when `enabled`, so `trace_truncated` was never set. Now `enabled` stays True until one step is offered past the cap; that step is dropped and the trace is marked truncated.
- **Shared test checks** in `tests/checks.py`: `run()` (cost from the view, h for the goal), `assert_valid_result`, `assert_valid_trace`. `tests/toy.py` gets `gbfs_trap_network` (GBFS 55 km vs optimal 21.5 km).

### D-029: Result model details (step 5, 2026-12-21)
- `path`, `path_roads`, `trace`, `frontier` and `explored` are **tuples**, not lists (the spec says `list`), so results stay immutable. `to_row()` joins them into strings for CSV.
- `found` and `re_expansions` are **derived properties** (`status == found`; `nodes_expanded - unique_nodes_expanded`), so they can never disagree with the counters.
- Extra fields beyond spec §6.1: `start`, `goal`, `mode`, `scenario`, `status`, `path_roads`, `trace_truncated`, plus the property `path_edges`. These save experiments from passing context around.
- **No path:** `path` and `path_roads` are empty, and `path_cost`, `path_km` and `path_minutes` are `math.inf`. This matches the Dijkstra oracle's "unreachable" value.
- `TraceStep.explored` lists each city once, in order of first expansion. RBFS re-expansions show up in the counters, not as duplicates in this list.
- Every algorithm calls `check_endpoints` (unknown start or goal → `ValueError`), so it is safe to call directly, not only through the facade.
- `runtime_ms` covers the whole search call. It includes trace recording unless `record_trace=False`, which is how experiments time searches.
- Trace notes come from shared helpers: `"Expand Ferizaj (h=32.4)"`, `"Goal reached: Prizren (cost 61.3)"`, `"Backtrack from Ferizaj: best f=51.2 > f_limit=48.0"`. Infinite values print as `∞`.

### D-028: Step 4 implementation choices (2026-12-21)
- `make_heuristic(cities, goal, mode)` takes a `Mapping[str, City]` (either `network.cities` or `view.cities`), not the whole network. It needs only coordinates, and this way the facade and tests can pass whichever they hold. Values are precomputed per goal, and the returned function is a dict lookup. An unknown goal → `ValueError`; an unknown node → `KeyError`.
- Proven by tests on the real data: the heuristic is **admissible** for all 30 × 30 (node, goal) pairs in all 4 configs (vs Dijkstra), and **consistent** on every edge for every goal.
- The oracle (`tests/reference.py`: Dijkstra + hop-count BFS) is itself checked against networkx. `types-networkx` was added to the dev group for pyrefly.
- Shared test cases: `ALL_CONFIGS` and `CONFIG_IDS` live in `tests/reference.py`, and the `network` and `ordered_pairs` fixtures in `tests/conftest.py`.

### D-027: Step 3 implementation choices (2026-12-21)
- `traffic.py` was built in step 3, not step 4, because `make_view` needs travel minutes. Its functions take plain values (base level, endpoints, scenario), not a `Road`, which avoids a circular import with `graph.py`.
- `Road.km_is_placeholder` is derived from `source == placeholder` and isn't stored separately. A road without `source` defaults to `manual`.
- `RoadNetwork.is_connected()` and `SearchGraph.reachable_from()` are helpers for tests and the UI. The algorithms never use them, and they are not a shortcut for "no path".
- `make_view` accepts any iterable of closed road ids.
- pyrefly `search-path` includes `tests`, so test helpers (`tests/toy.py`) can be imported as `toy`.

### D-026: No console-script entry point (2026-12-21)
The `uv init` placeholder `main()` and `[project.scripts]` are removed. The spec needs no CLI command, because modules run via `python -m kosovo_route_finder.<module>` and the app via `streamlit run`. An entry point can be added back if one is needed.

### D-025: Dependencies and tool configuration (2026-12-21)
All tools are set up in `kosovo-route-finder/pyproject.toml`:
- **Runtime** (`dependencies`): `streamlit`, `plotly`, `pandas`. The algorithm core itself imports the stdlib only.
- **`dev` group:** `pytest`, `pytest-cov`, `hypothesis` (random-graph tests), `ruff`, `pyrefly`, `networkx` + `types-networkx` (a second test oracle only; never imported by the package).
- **`report` group:** `matplotlib` (report PNGs; resolves O-04, so no kaleido) and `python-docx` (builds the Word report).
- Both groups are installed by default (`[tool.uv] default-groups`). Streamlit Cloud only needs the runtime deps.
- **ruff:** line length 100, target py313, rules `E W F I UP B SIM N PT RUF`, and `RUF001-003` ignored so en dashes and diacritics are allowed.
- **pyrefly:** checks `src` and `tests`.
- **pytest:** `--strict-markers --strict-config`; the `story` marker is deselected by default (`pytest -m story` runs it).
- **coverage:** branch coverage over `kosovo_route_finder`, with missing lines shown.

**Why:** the author asked to include and configure all the tools discussed. Versions are locked in `uv.lock`.

### D-024: Road `base_traffic` for alternatives is set deliberately by the author (2026-12-21)
Rush hour bumps every road touching a big city, so parallel roads only change rank when one is already `high` (it can't bump further) and the other isn't. low and medium bump almost equally (×1.40 vs ×1.43); corrected 2026-12-21, see `DATA.md`. The author sets these values, so that at least one rush-hour route change exists for the report. `test_story` checks this. Details are in `DATA.md`.

### D-023: Parallel roads are collapsed per search, to the cheapest (2026-12-21)
- `make_view` keeps, for each city pair, the cheapest open road under the active mode and scenario. Ties break by road id.
- Algorithms see a simple graph, so they need no changes and lose no speed.
- `SearchResult.path_roads` lists the road ids used.
- Closures apply per road id.
- **Why:** this models "a driver takes the best road between neighbouring cities". It makes traffic able to switch roads, and keeps the algorithms simple.

### D-022: Up to 3 roads per city pair, deduplicated (2026-12-21)
- Road ids are `<from>-<to>-<n>` (n = 1..3), and the loader checks for unique road ids instead of unique pairs.
- A route that passes within 2 km of another city is dropped, because it duplicates existing edges.
- An alternative is kept only if it overlaps a kept road ≤ 70%, **or** its km differs by > 5%. _(Changed by D-035: overlap only.)_
- Each unordered pair is queried once.
- **Why:** the author wants real alternatives without duplicate roads.

### D-021: Road km and type come from OSRM, via a one-time tool (2026-12-21)
- `tools/fetch_roads.py` sends one OSRM request per hand-picked pair (with alternatives) and writes `data/roads.json`, `data/road_geometry.json` and `data/roads_review.md`.
- Raw responses are cached in `data/raw/osrm/`.
- Requests are limited to 1 per second, with a generic User-Agent; only coordinates are sent.
- Road type comes from the road ref: R → highway, M → main, other → regional. _(Changed by D-035: R6/R7 or motorway class → highway.)_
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
The primary target is a local, offline demo. Deploying to Streamlit Community Cloud happens only if time is left. Keep a `requirements.txt` exported so the deploy stays possible. _(Corrected by D-048: the Cloud installs from `uv.lock`.)_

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

Nothing open. (O-13 was closed by D-047.)

## Notes for the report (not decisions, but worth explaining)

- RBFS re-expands heavily when h is weak. Time mode is the clearest case, since h assumes 110 km/h with no traffic. Kamenicë→Deçan in rush hour takes 8,074 RBFS expansions vs 27 for A\*, for the same optimal cost (D-031).
- RBFS can't prove that no path exists (exponential); it hits the cap. BFS, GBFS and A\* answer "no path" quickly, because their explored set bounds the work.

- **RBFS's memory edge is small on this graph.** Average `max_memory` is RBFS 13.2 vs A\* 13.8 (distance) and 14.8 vs 17.3 (rush hour), and on 222 of 870 distance pairs RBFS holds *more* than A\*. With 30 cities and short paths, A\* never stores many nodes, while RBFS stores every sibling along its path. The linear-vs-exponential gap only shows on big graphs; the report should say so, not overclaim (D-033).
- The GBFS route is identical across **all** modes and scenarios. Time-mode `h` equals distance-mode `h` times a constant, so the GBFS expansion order never changes. This is expected, not a bug.
