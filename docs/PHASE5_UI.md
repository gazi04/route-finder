# Phase 5 plan: full UI

_Status: **done 2026-12-23, all 10 steps** (planned and approved the same day). Open: the author's own run of the demo checklist (step 9). 3 review cycles (log in §6). Decisions: D-006, D-018, D-031, D-040, D-042, D-043, D-044._

## Context
Phase 4 gave a working app: one algorithm, one route, result cards. The project's point is *how* the algorithms search and how they compare (spec §1), and the app can't show that yet. Phase 5 adds it: step-by-step replay, an "All" comparison, charts and a text explanation (spec §7). Every search already records its trace, so **the algorithms don't change**.

## 1. What Phase 5 is and does
| Part | What the user sees |
| - | - |
| **Step replay** | A slider with First / Previous / Next / Last buttons. At each step the map shows explored, frontier and current cities, with the step's note below |
| **City hover** | State of the city at this step, its place in the frontier, and its known g/h/f |
| **"All" option** | One Search runs GBFS, A\*, RBFS and BFS; the map draws all four routes |
| **Comparison table** | One row per algorithm; optimal rows highlighted, the others show how much worse they are |
| **Bar charts** | Cities expanded, max memory, path cost |
| **Explanation box** | A few sentences built from the actual numbers |

**Out of scope:** autoplay, exports, experiments (Phase 6), Albanian text (report only, D-008).

**Fixed rules:** English UI; offline; results change only on Search (D-040); `app.py` stays thin and calls only `run_search`; one colour per algorithm.

## 2. Facts measured on the real data (they shape the design)
| Fact | Consequence |
| - | - |
| Median trace is 4–43 steps; RBFS can reach the 5,000-step cap | Buttons as well as a slider; show a truncation note |
| A cut-off start gives a **1-step** trace, and `st.slider` raises an error when min == max | No slider or buttons for a 1-step trace |
| A\* and RBFS took the same roads on every pair and config | Routes always overlap: draw them with nested widths |
| In RBFS a city is often both explored *and* in the frontier | Grey fill + separate yellow ring, so both show |
| GBFS expanded *more* cities than A\* on 1 distance pair; RBFS holds more memory than A\* on 222 of 870 | Text must handle "more", "fewer" and "the same" |
| RBFS can expand thousands of cities vs about 27 for A\* | A value label on every bar, or small bars are unreadable |
| A trace step stores g/h/f only for its **current** city | Hover shows a city's last recorded values; nothing is invented for the frontier |
| Map build takes about 21–31 ms, copying a figure about 36 ms | Rebuild the map each step; no figure cache |
| Streamlit 1.68 hashes the figure into the chart's id, and its frontend reads a new figure only on remount | **Zoom probably resets at each step.** `uirevision` can't prevent it (corrects D-041). See step 5 |

## 3. Files
| File (under `kosovo-route-finder/`) | Change |
| - | - |
| `src/kosovo_route_finder/config.py` | 3 step colours |
| `src/kosovo_route_finder/display.py` | `ALL`, `ALGORITHM_CHOICES`, `step_text`, `city_info` |
| `src/kosovo_route_finder/compare.py` | **new**, pure: table rows, table style, explanations |
| `src/kosovo_route_finder/viz.py` | step layers and nested routes in `build_map`; new `build_charts` |
| `app.py` | "All", replay fragment, comparison section |
| `tests/` | new `test_compare.py`; extend `test_config`, `test_display`, `test_viz`, `test_app`, `test_story` |

**Reused:** `run_search`, `SearchResult.trace`, `make_heuristic`, `values_text` (`algorithms/_common.py`), `status_message`, `route_text`, `minutes_label`, `metric_values`, `hop_rows`, `road_shape`, `ALGORITHM_COLORS`, `ALGORITHM_ORDER`.

## 4. Steps
After every step: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyrefly check`. The replay comes first because it is the riskiest part and is useful without "All".

### Step 1: Step colours (`config.py`) ✅ done 2026-12-23
_Result: as planned, plus a test that the three colours are distinct._

- **What:** `EXPLORED_COLOR = "#9e9e9e"` (grey), `FRONTIER_COLOR = "#fbc02d"` (yellow), `CURRENT_COLOR = "#ff6d00"` (orange), as in spec §7.2.
- **Test:** add them to the hex-colour test.

### Step 2: Step text (`display.py`) ✅ done 2026-12-23
_Result: as planned; hover lines are joined with `<br>` for Plotly. The latest values come from one forward pass over the trace up to the step (simpler than backward; 0.4 ms at step 5,000). 10 new tests, one of which checks every city at every step for all four algorithms._

- **What:** the words for one step, with no Streamlit import.
- **How:**
  - `ALL = "All"`; `ALGORITHM_CHOICES = (*ALGORITHM_ORDER, ALL)`. `ALL` is a UI choice, never a registry key.
  - `step_text(result, step_no) -> str`: `"Step 3 of 21: Expand Ferizaj (h=32.4)"`. `step_no` counts from 1, like `TraceStep.step`.
  - `city_info(result, step_no, cities) -> dict[str, str]`: hover text for every city.
    1. Name.
    2. State: `Current`, `Frontier, place 2 of 7`, `Explored`, or `Not reached yet`. For RBFS, `Frontier` has no place number, because its next city isn't always the first in the list. An RBFS city that is both explored and in the frontier shows both.
    3. Values: from the latest step up to `step_no` where the city was `current`, formatted with `values_text`. For an RBFS backtrack step, f is the backed-up value.
    4. A city without recorded values shows only `h`, from `make_heuristic`. BFS uses no h, so it shows none (detected by `trace[0].h is None`).
    - One backward pass over the trace collects the latest values, at most 5,000 steps.
- **Tests:** each state; an RBFS city in both sets; BFS without values; a backtrack's f; every city present at the first and last step.

### Step 3: Step layers and nested routes (`viz.build_map`) ✅ done 2026-12-23
_Result: as planned, 7 new tests. One addition: Plotly hides a trace with no points, legend entry included, so an empty layer holds one blank point. Without `step`, 36 sample maps are byte-identical to Phase 4's. Not yet seen in a browser (step 5)._

- **What:** the map can show one step and several overlapping routes.
- **How:** two new keyword arguments, `step: TraceStep | None = None` and `city_info: Mapping[str, str] | None = None`. Without them the figure is the same as today.
  - **Nested routes:** widths go up by 4 px from the top route down. With four: BFS 18, RBFS 14, A\* 10, GBFS 6 on top. One route stays at 6. Drawn in reverse `ALGORITHM_ORDER`, skipping results without roads *before* widths are assigned.
  - **Step layers**, above the routes and **below** the `Cities` trace, so they never cover a name: `Current` (orange disc, 22), `Explored` (grey disc, 14), `Frontier` (yellow ring, `circle-open`, 18, line 3). Leave the current city out of `Explored`, or a grey disc would cover the orange one.
  - All three layers are always added when `step` is given, even if empty, so the legend doesn't jump.
  - Step layers use `hoverinfo="skip"`. The `Cities`, start and goal markers carry the `city_info` text, so each city has one hover.
- **Tests:** same figure without `step`; the cities in each layer; an RBFS overlap; empty layers; hover text; widths and order for 1, 2 and 4 routes.

### Step 4: Replay in the app (`app.py`), one algorithm ✅ done 2026-12-23
_Result: as planned (`map_with_replay` is the fragment, `replay_controls` the buttons and slider); 6 new `AppTest` cases. Pressing Search again with the same inputs keeps the current step._

- **What:** move through the search without re-running it.
- **How:** put the map and the controls in one `@st.fragment` function, so a slider move reruns only that part.
  1. Reserve the map's place with `st.container()`, because the slider sits below the map but its value is needed first.
  2. **Reset rule:** keep a token `(query, algorithm)` in session state. If it changed, set `step` to the last step, so the finished search shows first (for a truncated trace: the last recorded step). Set it before the slider is created.
  3. If the trace has more than 1 step: First / Previous / Next / Last buttons (`on_click` callbacks that change `step` within bounds, disabled at the ends) and `st.slider("Step", 1, n, key="step")`.
  4. Show `step_text` under the slider. If `trace_truncated`: "Only the first 5,000 steps are recorded; the counts cover the whole search", with the number from `MAX_TRACE_STEPS`.
  5. Draw the map into the reserved place, with `step=result.trace[step_no - 1]` and `city_info(...)`.
  - Before the first Search: the map only, no controls.
- **Tests (`AppTest`):** starts on the last step; Previous and the slider change the text; First and Last disable the right buttons; a new Search resets; changing an input without Search doesn't; a cut-off start shows no slider and no error; the truncation note.
- **Existing test to adapt:** `test_traffic_input_only_in_time_mode` reads `at.caption[0]`; search all captions instead.

### Step 5: Author checks the replay in a browser (gate) ✅ done 2026-12-23
_Result: the author rejected the zoom reset, so the map no longer uses `st.plotly_chart` (D-043)._
- _**Cause:** `st.plotly_chart` rebuilds the chart when its figure changes; the map also blinked for about 60 ms._
- _**Fix:** `mapview.py`, a small Streamlit component that updates one chart in place with `Plotly.react`. Not the `frames` fallback below: this keeps the slider, the buttons and the `AppTest` tests, and needs no limit on trace length._
- _**Checked in headless Brave** (it is installed; "no browser" below was wrong): the zoom stays with Next, slider keys and slider drag, with no blink. Hover works, a new destination resets the view, and everything loads from localhost. Resizing the browser window shifts the zoom a little (accepted). Step 8 fixed one more zoom case._
- _**Found on the way:** Streamlit replaces the component's container when the "Inputs changed" note appears above the map, so the script keeps the chart element itself and moves it into the new container._

_The original plan for this step:_

- **Why:** `AppTest` can't see zoom or flicker, and this machine has no browser that Claude can drive.
- **Check:** press Next ten times; zoom in and press Next; drag the slider.
- **Expected:** zoom resets at each step. The whole country stays in view, so this is acceptable if there is no bad flicker.
- **If it isn't acceptable:** move the replay into Plotly itself (figure `frames` with Plotly's own slider). It keeps zoom and needs no reruns, but it needs a frame limit for long RBFS traces and can't be driven by `AppTest`. Decide with the author; don't build it in advance. Only steps 3–4 would change, since steps 6–8 don't depend on how the replay is drawn.

### Step 6: Comparison logic (`compare.py`) ✅ done 2026-12-23
_Result: as planned, 25 new tests plus the all-pairs check in the story suite. Small choices: `comparison_rows` also takes `cities` (for the route names); the minutes column is "Time (min)" or "Time (min, normal traffic)"; runtime shows 2 decimals, since many searches take under 0.1 ms; the highlight colour is `config.OPTIMAL_COLOR`._

- **What:** pure functions that turn four results into a table and sentences.
- **How:**
  - `optimal_cost(results) -> float | None`: A\*'s cost when it found a route. A\* is proven optimal, so it is the reference.
  - `is_optimal(result, best)`: `math.isclose(..., rel_tol=1e-9)`, because the same route summed in another order can differ by rounding.
  - `comparison_rows(results)`: Algorithm, Route, Distance (km), minutes (label from `minutes_label`), Vs optimal, Cities expanded, Re-expanded, Max memory, Runtime (ms). `Vs optimal` is `Optimal`, `+12.3 km (+18.2%)`, `+<0.1 min` for a tiny difference (6 real cases would otherwise read "+0.0"), `No route` or `Stopped at limit`. Infinite values become `None`.
  - `style_table(rows) -> Styler`: light green for optimal rows, 1 decimal, `–` for missing values.
  - `explain_all(results) -> list[str]`:
    1. GBFS vs A\*: extra cost, and cities expanded (fewer / more / the same).
    2. RBFS vs A\*: the same cost, its re-expansions, and memory (less / more / the same).
    3. BFS: fewest roads, and what that costs in km or minutes.
    4. Time mode only: GBFS ignores traffic, so it visits the same cities in every scenario.
    - No route: BFS, GBFS and A\* prove it after n expansions; RBFS either proves it or stops at its limit.
  - `explain_one(result) -> list[str]`: what guided this algorithm, its own numbers, whether it guarantees the best route, and a pointer to "All".
- **Tests:** every wording branch, using real pairs found by search plus `dataclasses.replace`; BFS, GBFS and A\* optimal and not; no route; limit; a tiny difference. In `test_story.py`, reusing its all-pairs fixture so the default run stays fast: for every pair and config the text builds and never contains `inf` or `nan`.

### Step 7: Bar charts (`viz.build_charts`) ✅ done 2026-12-23
_Result: as planned, 4 new tests; rendered in headless Brave for a normal, a long and a no-route search. Choices: thin bars with rounded tops, no y-axis ticks (every bar has its value), panels "Cities expanded", "Max memory (cities)" and "Route cost (km / min)". Rendering showed that Plotly shrinks long labels to the bar's width; fixed with `constraintext="none"`._

- **What:** one figure with three panels: cities expanded, max memory, path cost (km or min).
- **How:** `make_subplots(rows=1, cols=3)`, one bar per algorithm in `ALGORITHM_ORDER` and its fixed colour, a value label on every bar, y axes from zero, no legend. Linear scale, since a log axis distorts bar lengths. No route → no bar, label `–`. Read the `dataviz` skill before writing it.
- **Not shown:** runtime. It includes trace recording and changes per run; Phase 6 measures it properly.
- **Tests:** panel titles, values, colours, labels, both units, the no-route case.

### Step 8: "All" in the app ✅ done 2026-12-23
_Result: as planned, 6 new `AppTest` cases, checked in headless Brave. Found and fixed there:_
- _**Zoom:** changing an input could still lose the zoom (step 5's check missed it: Plotly's `uirevision` fails when the chart is moved and resized at once). `mapview.py` now carries the zoomed ranges over itself. Checked for every input, replay switch, step button and a new search with the same cities. A double click or other cities show the whole country._
- _**Table:** Route is the last column, because a long route pushed the numbers out of view._

- **What:** one Search compares all four algorithms.
- **How:**
  - The algorithm radio uses `ALGORITHM_CHOICES`; GBFS stays the default.
  - `results_for(query) -> dict[str, SearchResult]`: one entry, or four for `ALL`, each through the existing `cached_search`. No separate `cached_run_all` (planned in Phase 4): this way "All" and single searches share cache entries.
  - In the replay, "All" adds a horizontal radio "Replay" (GBFS first) to choose the trace. All four routes stay drawn (spec §7.2).
  - Below the map:
    - **one algorithm:** warning, route, cards and road table as today, then the explanation
    - **All:** warnings, table, charts, explanation
  - Warnings are deduplicated, since three algorithms give the same "No route" text.
  - Escape `*` in explanations before `st.markdown`; otherwise two "A\*" in a sentence turn the text between them italic.
  - Caption under the results: runtime includes recording the steps and varies per run.
- **Tests (`AppTest`):** four rows equal to `run_search`; two charts on the page (map and bars); switching Replay resets the step; the no-route case with RBFS at its limit gives exactly two warnings; the "Inputs changed" note still works; the single view has no comparison table.

### Step 9: Final verification ✅ done 2026-12-23 (the author's own run of the checklist is still open)
_Result: one small flaw found and fixed: without a route, empty table cells showed "None" instead of "–" (seen only in the browser)._
- _**Tests:** 401 pass with warnings as errors, 25 story checks pass, coverage 100% (branches too), ruff and pyrefly clean. Every test file also passes on its own._
- _**Fuzz** (scratch only): 563 random `AppTest` sessions, 4,840 screens. On each one the map layers, step text, table or cards, explanation, warnings and the "Inputs changed" note equal a fresh search._
- _**Demo checklist** in headless Brave with every address except localhost blocked: all items pass, no JavaScript errors. Good rush-hour example: Deçan → Kamenicë with A\* (via Gjakovë and Ferizaj in Normal, via Pejë and Prishtinë in Rush hour)._

1. `uv run pytest`, `uv run pytest -m story`, `uv run pytest --cov` (100%), ruff, pyrefly.
2. A throwaway `AppTest` fuzz, as in Phase 4: random inputs, steps and replays, with no exceptions and the table always equal to fresh searches.
3. The author's demo checklist in a browser, Wi-Fi off:
   - [ ] GBFS, Prishtinë → Prizren: step from first to last, hover cities
   - [ ] All, distance and time: routes, table, charts and text agree
   - [ ] Normal vs Rush hour on a pair where A\*'s route changes
   - [ ] Kamenicë → Deçan, time, RBFS: long trace, truncation note
   - [ ] cut off Leposaviq with All: "No route" and the RBFS limit
   - [ ] cut off the start city: no slider, no error

### Step 10: Docs ✅ done 2026-12-23
STATUS, PLAN, DECISIONS and CLAUDE.md updated, steps marked done in `PHASE5_UI.md`. The author commits.

## 5. Risks
| Risk | Answer |
| - | - |
| Map flicker or zoom reset | Early gate at step 5, with a known fallback |
| Fragment-only reruns aren't covered by `AppTest` (it reruns the whole script) | Manual check at step 5 |
| Four overlapping routes hard to read | Nested widths; the table names each route |
| UI polish eats report time (D-011) | Scope is the spec list only |

## 6. Review log
- **Cycle 1 (draft checked against all 870 pairs × 4 configs):**
  - tiny cost differences would read "+0.0" → `+<0.1`
  - RBFS "place 2 of 7" would mislead → no place number
  - step discs would cover city names → drawn below them
  - the all-pairs text test moved to the story suite
- **Cycle 2 (replay flow prototyped with `AppTest`, in memory):**
  - the token reset, "All" switching, the hidden Replay radio and button states work as planned
  - an input change without Search keeps the step
  - a 1-step trace needs the slider hidden (confirmed: Streamlit raises an error)
  - a pandas `Styler` table works in `st.dataframe`
- **Cycle 3 (efficiency and order):**
  - no `cached_run_all`: "All" reuses the single-search cache
  - no figure cache: copying is slower than building
  - only the replay fragment reruns on a slider move
  - the riskiest part (map redraw) is checked by the author before the comparison is built
- **Not verified:** how the redraw looks in a real browser. The zoom reset is read from Streamlit's code, not seen; step 5 settles it.
