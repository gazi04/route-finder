# Phase 6 plan: experiments

_Status: **done 2026-12-23, all 11 steps; the author's check of the wording, charts and cases is open** (planned and approved 2026-12-23). 3 review cycles (log in §6). Decisions: D-008, D-016, D-017, D-025, D-033, D-045, D-046, D-047._

## Context
The report is graded most (D-011) and none of it exists yet. The app shows one query at a time; the report needs evidence over **all** routes: how often GBFS is wrong, by how much, what A\* and RBFS pay for being optimal, and what traffic changes. Phase 6 builds one command that produces every number, table, chart and example for the report's results chapter (spec §8). The algorithms and the app's behaviour don't change.

## 1. What Phase 6 is and does
`uv run python -m kosovo_route_finder.experiments` runs 4 algorithms × 870 ordered pairs (D-016) × 4 configurations (distance; time with no traffic, normal, rush hour) = **13,920 searches**, each 5 times (D-017). It writes to `kosovo-route-finder/results/` (tracked in git):

| Output | Content | Language |
| - | - | - |
| `experiments.csv` | One row per search, every `SearchResult` metric (about 3 MB) | English |
| `summary.csv`, `runtime.csv`, `hops.csv`, `traffic.csv`, `directions.csv`, `cutoff.csv`, `cases.csv`, `case_steps.csv` | The summaries of step 3, the cases of step 4 and case 1 step by step | English |
| `run_info.json` | Date, Python version, CPU model, repeats, search counts. No user or host name | English |
| `report/*.png` | 6 charts and 5 route maps, 300 dpi | **Albanian** |
| `report/tables.docx` | The same tables, ready to copy into the report | **Albanian** |

It also prints a short summary and the 5 example cases in English.

**Out of scope:** writing the report (8–13 January), any app change, closures beyond the cut-off test, new roads.

**Fixed rules:** 47 city pairs stay (author, 2026-12-23; closes O-07); works offline; same input → same output, except runtimes; matplotlib, no kaleido (D-025, `report` group); one colour per algorithm.

## 2. Facts measured on the real data (they shape the design)
| Fact | Consequence |
| - | - |
| A full run with 5 repeats takes about 8 s on one core | No multiprocessing: it would disturb the timing and save nothing |
| `run_all` builds a new view per call. Timing that way makes BFS look about 50% slower (0.015 vs 0.010 ms), because it runs first on cold data | Build one view per configuration, repeat each search on it |
| Single searches take 0.008–35 ms | Compare medians and ratios, never claim absolute speed; state the CPU |
| RBFS averages are pulled up by a few pairs (rush hour: mean 168 expansions, median 23, max 8,074) | Always show mean **and** median |
| Expansions span 3 to 11,136 | Dots on a log axis, not bars (a log axis distorts bar lengths) |
| GBFS non-optimal on 322 / 288 / 369 / 422 of 870 pairs (distance / none / normal / rush); average extra cost 6.9 / 7.1 / 6.5 / 9.9% over all pairs, 15–22% over the non-optimal ones | Name which average it is; give both |
| GBFS's cities and expansions are the same in all 4 configurations. A\*'s route changes on 108 pairs from normal to rush hour | One traffic table, no chart for it |
| RBFS memory vs A\*: 13.2 vs 13.8 (distance), 14.8 vs 17.3 (rush). The gap grows with route length (6 roads: 23 vs 28) | Chart by number of roads; don't overclaim (D-033) |
| GBFS isn't symmetric: A→B and B→A cost differently on 178 of 435 pairs. A\* always costs the same | A table; one worst case shows it (reverse direction is optimal) |
| BFS is longer than A\* on 355 distance pairs, but on 115 of them it uses **as many** roads: only its tie-break is unlucky. The largest gap (66.8 km) is such a pair | The BFS example must use strictly **fewer** roads than A\* |
| Many example cases tie, mostly with their own reverse | A fixed tie rule (step 4) |
| Only 28 pairs are 6 roads apart and 4 are 7 | Merge into "6+" |
| A\* and RBFS take the same roads everywhere | One map line for both |
| Cutting off a city: BFS, GBFS, A\* prove "no route" after 29 expansions; RBFS stops at 200,000 (about 0.55 s) | Small cut-off table, about 2 s |

## 3. Files
| File (under `kosovo-route-finder/`) | Change |
| - | - |
| `src/kosovo_route_finder/search.py` | make `_run` public as `run_on_view(view, algorithm, start, goal, *, record_trace=True)` |
| `src/kosovo_route_finder/experiments.py` | **new**: run, summaries, cases, CSV files, command line |
| `src/kosovo_route_finder/report_labels.py` | **new**: every Albanian label in one place (D-008), number format |
| `src/kosovo_route_finder/report_charts.py` | **new**: matplotlib charts and maps |
| `src/kosovo_route_finder/report_tables.py` | **new**: Albanian tables, Word file |
| `tests/` | new `test_experiments.py`, `test_report_labels.py`, `test_report_charts.py`, `test_report_tables.py`; extend `test_search.py`, `test_story.py` |

**Reused:** `make_view`, `make_heuristic`, `SearchResult.to_row`, `compare.is_optimal`, `display.ALGORITHM_ORDER`, `mapdata.road_shape` / `load_border` / `load_road_geometry`, `ALGORITHM_COLORS`.

Only `report_charts` and `report_tables` import matplotlib and python-docx. The app imports none of the new files, so its installed dependencies stay the same.

## 4. Steps
After every step: `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyrefly check`. Numbers come first, then the pictures of them.

### Step 1: Run on a shared view (`search.py`) ✅ done 2026-12-23
_Result: as planned. `run_on_view` also rejects an unknown algorithm or city, since it is public now, and `run_all` builds h once instead of four times. 19 new tests._

- **What:** let the experiments reuse one view for many searches.
- **How:** rename `_run` to `run_on_view` with a docstring; `run_search` and `run_all` call it. It takes an optional ready heuristic, so h is built once per goal. No behaviour change.
- **Tests:** equal to `run_search` for every algorithm (runtime aside).

### Step 2: The runner (`experiments.py`) ✅ done 2026-12-23
_Result: as planned, 8 tests. The full run gives 13,920 rows in 8.7 s; every repeat was identical, and the counts and averages equal §2. Configuration names in the CSV: `distance`, `time_no_traffic`, `time_normal`, `time_rush_hour`._

- **What:** all searches → one table.
- **How:**
  - `CONFIGS`: the 4 (mode, scenario) pairs.
  - `run_experiments(network, pairs, repeats=5) -> pd.DataFrame`. Per configuration: one view, one h per goal; per pair and algorithm: `repeats` runs in a row with `record_trace=False`.
  - `runtime_ms` is the median. All other fields must be equal across repeats, otherwise raise an error: a free determinism check on 13,920 searches.
  - Rows are `to_row()` without the two trace columns, plus `config`, `optimal_cost` (A\*'s), `is_optimal`, `extra_cost`, `extra_pct` and `hops` (BFS's number of roads: how far apart the cities are).
  - `is_optimal` uses the existing tolerance; optimal rows get exactly 0 extra.
- **Tests:** on a few pairs: row count and columns, values equal to `run_search`, median used, unequal repeats raise.

### Step 3: Summaries (`experiments.py`) ✅ done 2026-12-23
_Result: as planned, 6 tests on hand-made tables. All summaries take 0.1 s, the cut-off test about 2 s. Notes:_
- _The cut-off table has no runtime column, so its file stays the same on every rerun._
- _`extra_pct_mean` is over all pairs, `extra_pct_mean_worse` over the non-optimal ones (empty for A\* and RBFS)._
- _**New for the report:** RBFS holds slightly **more** memory than A\* on neighbouring cities and less on longer routes: from 3 roads on by distance, from 2 on by time (rush hour: 6.1 vs 5.8 at 1 road, 23.3 vs 27.7 at 6+). BFS depends on the direction too, on 18 of 435 pairs, because of its tie-break. Normal traffic changes A\*'s route on 306 pairs compared with no traffic; rush hour changes it on 108 compared with normal and on 346 compared with no traffic._

- **What:** pure functions, table in, table out.
- **How:**
  - `summary`: per configuration and algorithm: mean, median, max of expansions; mean and max memory; mean and median re-expansions; % non-optimal; mean extra % over all pairs and over non-optimal pairs; max extra %.
  - `extra_cost_bands`: pairs per algorithm that are optimal, ≤10, 10–25, 25–50, 50–100, >100% worse (in `summary.csv` as extra columns).
  - `runtime`: mean and median ms, and the ratio of medians to GBFS. Kept apart so a rerun changes only this file, `run_info.json` and the runtime column.
  - `hops`: mean expansions, memory and extra % by 1–5 and 6+ roads, with the number of pairs.
  - `traffic`: pairs whose route changes between scenarios, per algorithm.
  - `directions`: pairs whose cost depends on the direction, per algorithm.
  - `cutoff(network)`: each city with one neighbour (found from the data: Dragash, Han i Elezit, Leposaviq, Zubin Potok), all its roads closed, searched from Prishtinë.
- **Tests:** a small hand-made table with known answers for each function; cut-off cities and statuses.

### Step 4: Example cases (`experiments.py`) ✅ done 2026-12-23
_Result: as planned, 8 tests, plus a story check that searches the best pair for every rule again without `pick_cases`. Notes:_
- _Case 4 is Mitrovicë → Shtime; the plan first listed its reverse, which loses the tie by id._
- _`cases_table` also holds the reverse direction of case 1 and the normal-traffic search of case 2, since the report compares them._
- _**For the report:** in case 1 GBFS isn't even faster: both expand 5 cities. In case 2 GBFS stays on Klinë – Gjakovë – Prizren, which rush hour slows from 77.3 to 109.6 min, while A\* drives 119.0 km instead of 71.9 to arrive in 86.6 min._

- **What:** 5 cases picked by rule, never by name (D-033), so they stay right if data changes.
- **How:** `Case` (key, configuration, start, goal, value) from `pick_cases(df)`. Values are rounded to 6 decimals before ranking. Ties: fewer A\* roads, then start id, then goal id.

| # | Rule | On today's data |
| - | - | - |
| 1 | Largest GBFS extra %, distance | Prishtinë → Klinë: 152.4 vs 69.6 km (+119%). The reverse is optimal |
| 2 | Rush hour changes A\*'s cities, not GBFS's; most minutes saved against staying on A\*'s normal route | Klinë → Prizren: 86.6 instead of 106.5 min |
| 3 | Most RBFS re-expansions, any configuration | Kamenicë → Deçan, no traffic: 11,136 expansions vs 27 |
| 4 | BFS uses **fewer** roads than A\* but the most extra km | Mitrovicë → Shtime: 135.0 vs 79.7 km, with 4 roads instead of 5 |
| 5 | GBFS optimal with the most expansions saved vs A\* (when GBFS is useful) | Vushtrri → Dragash, rush hour: 5 vs 29 |

  - Case 1 also stores both searches' expansion order with h, g and f from the trace. It shows *why* GBFS fails: Suharekë (h = 35.4) looks closer than Fushë Kosovë (42.2). This is the report's key example.
- **Tests:** each rule and the tie rule on small tables; case 1 on the real network. In `test_story.py`: all 5 cases exist and meet their rule, reusing its all-pairs results.

### Step 5: Albanian labels (`report_labels.py`) ✅ done 2026-12-23 (the author's wording check is open)
_Result: as planned. A test fails if a table column, configuration, case, status or step event has no label, or if a label is no longer used. Wording choices to check:_
- _*rrugë* = one road, *shteg* = a whole route (first *itinerar*, changed by D-051); the plan used *rrugë* for both, which would be ambiguous in the tables._
- _*jooptimal* in one word, *zgjerim* / *rizgjerim* for expansion, *fronti i kërkimit* for the frontier._
- _Numbers: decimal comma, and a space between thousands that never breaks across lines._

The author checks the wording here or, at the latest, in step 10; it doesn't block steps 6–9, because a change is one line and a rerun.
- **What:** one dictionary, one switch.
- **How:** algorithm names stay. Main terms:

| English | Albanian |
| - | - |
| Distance (km) / Time (min) | Distanca (km) / Koha (min) |
| By distance | Sipas distancës (D-047) |
| By time: no traffic / normal / rush hour | Sipas kohës, pa trafik / trafik normal / trafik i rënduar (D-047) |
| Cities expanded | Qytete të zgjeruara |
| Re-expansions | Rizgjerime |
| Max memory (cities) | Memoria maksimale (qytete) |
| Non-optimal routes (%) | Shtigje jooptimale (%) |
| Extra cost vs optimal (%) | Kosto shtesë (%) |
| Mean / Median | Mesatarja / Mediana |
| Number of roads on the route | Numri i rrugëve |
| Runtime (ms) | Koha e ekzekutimit (ms) |

  - `number(value, decimals)`: decimal comma and a space for thousands (`11 136`, `18,6`), used by charts and tables alike.
- **Tests:** every configuration, algorithm and column has a label; number format.

### Step 6: Charts (`report_charts.py`) ✅ done 2026-12-23
_Result: as planned, six charts in about 2 s, looked at in colour and in grey. Differences from the plan:_
- _`expansions.png` and `runtime.png` have one panel per configuration, with the median (filled) joined to the mean (hollow). `runtime.png` shows the mean too, since RBFS's is 3 to 8 times its median._
- _Found by looking: overlapping end labels of A\* and BFS, and "optimal" looking like "up to 10%" in a grey print. Both are fixed and tested. A test also showed that fixed axis limits could hide a slow runtime, so the limits follow the data._
- _After the new configuration names (D-047), the labels in `non_optimal.png` are on two lines, because they ran into each other; tested._
- _In `extra_cost.png`, bands under 4% have no number (no room); the table has them._

- **What:** six PNGs, readable in Word at full text width and in grey print.
- **How:** matplotlib's `Figure` directly (no `pyplot`: no global state, no display needed), 6.3 in wide, 300 dpi, DejaVu Sans (ships with matplotlib, has ë and ç). Each algorithm has its colour **and** its own marker or hatch. Values are labelled. Titles go in the Word caption, not the image. Read the `dataviz` skill first.

| File | Shows | Form |
| - | - | - |
| `expansions.png` | Median and mean expansions per configuration | dots, log axis |
| `non_optimal.png` | % non-optimal routes, GBFS and BFS | grouped bars |
| `extra_cost.png` | GBFS extra-cost bands per scenario | stacked horizontal bars |
| `memory_by_hops.png` | Mean max memory by number of roads, rush hour | lines, 4 algorithms |
| `expansions_by_hops.png` | Mean expansions by number of roads, rush hour | lines, log axis |
| `runtime.png` | Median runtime per configuration | dots, log axis |

- **Tests:** plotted values equal the tables, colours, Albanian labels, valid PNG written. Same input gives the same bytes.

### Step 7: Route maps (`report_charts.py`) ✅ done 2026-12-23
_Result: five maps in about 4 s, looked at. Differences from the plan:_
- _Every map draws **two** algorithms, also where they take the same route: the first as a wide line, A\* as white-edged dashes on top. The cost and the expansions of both are in the legend._
- _The maps are zoomed to the routes instead of showing the whole country; the first version was too small to follow._
- _City names are placed automatically where they cover the least; tests check that none overlaps another or leaves the map._
- _**For the report:** in case 1 GBFS drives towards Klinë first, turns off to Suharekë and Malishevë, and then comes back to the same road through Drenas._

- **What:** one map per case, since a picture explains a wrong turn better than a table.
- **How:** border, grey roads with their real shapes, cities; the two compared routes in algorithm colours, one solid and one dashed; names only for cities on those routes. Case 2 has two panels (normal, rush hour). Cases 3 and 5 compare effort, not routes, so they show one route with the expansion counts beside it. Aspect ratio as in `viz.MAP_SCALE_RATIO`.
- **Tests:** the drawn roads equal `path_roads`; panel count; works without the geometry file.

### Step 8: Tables in Albanian (`report_tables.py`) ✅ done 2026-12-23
_Result: `save_docx` writes 9 tables on 3 A4 pages, checked by eye in LibreOffice (not in Word). Differences from the plan:_
- _Nine tables, not eight: the summary was too wide for a page, so it is two tables (work and memory; route quality)._
- _The captions use Word's own numbering, so they renumber when the tables are copied into the report (select all, then F9)._
- _The bands table has only GBFS and BFS, because A\* and RBFS are always optimal. The cases table has only the two algorithms each case compares; `cases.csv` has all four._
- _The step table shows the first 3 cities of the frontier; `case_steps.csv` has all of them._
- _A table without groups (traffic) never breaks across pages; its first two columns are wide enough for the names of D-047 on one line._
- _The file has no date of writing inside, so equal results give an identical file._

- **What:** `tables.docx` with 8 captioned tables: summary, extra-cost bands, traffic, directions, runtime, cut-off, cases, case 1 step by step.
- **How:** each table is a function returning Albanian headers and formatted rows; one helper writes them with python-docx as real Word tables. The report script (January) reuses the same functions.
- **Tests:** reopen the file: table count, headers, a few cells, decimal commas.

### Step 9: Command line and the real run ✅ done 2026-12-23
_Result: one command writes 22 files (5.3 MB) to `results/` in about 18 s. Every PNG and the Word file were looked at. Notes:_
- _A second run gave the same files except for the runtimes (`runtime.csv`, the runtime column of `experiments.csv`, `runtime.png`, `tables.docx`)._
- _**The laptop was on battery** for this run. The median runtimes of two runs differed by at most about 4%, and the ratios to GBFS by at most about 7% (RBFS, normal traffic). Rerun plugged in on 2026-12-23: the same results, and almost the same runtimes. `results/` holds that run._
- _New files are written to a temporary folder first and then moved, so an error while computing or drawing leaves the old results as they were._
- _`--no-report` leaves an existing `report/` folder as it is, so its runtimes can then be older than the CSV files._

- **What:** `main()` ties it together.
- **How:** `--repeats N` (default 5), `--out DIR` (default `results/`), `--no-report` (CSV only; matplotlib and python-docx are then not even imported). Compute everything first, then write, so an error never leaves a half-updated folder. Fixed row order and rounding keep git diffs small. CSV in UTF-8 with BOM, so Excel shows ë. `RESULTS_DIR` goes in `config.py`.
- Then run it on a quiet computer, plugged in, and **look at every PNG and the Word file**.
- **Tests:** a run into a temporary folder on a few pairs creates every file; two runs differ only in runtimes and date.

### Step 10: Verification ✅ done 2026-12-23 (item 5, the author's check, is open)
_Result: 496 tests and 26 story checks pass, coverage 100%, ruff and pyrefly clean. The independent script made 94,444 checks with 0 differences; its Dijkstra is its own, not the tests'. All numbers match §2. The offline run (network switched off) gave the same results apart from runtimes._

1. Full tests, story, coverage 100%, ruff, pyrefly.
2. Recompute the summary independently from `experiments.csv` in a throwaway script (plain Python, no pandas) and compare; check A\* costs against the tests' Dijkstra.
3. Check the numbers against §2 of this plan. A difference must be explained.
4. Offline run. `git status` shows only expected files.
5. **Author:** Albanian wording, charts, cases.

### Step 11: Findings and docs ✅ done 2026-12-23
_Result: [`RESULTS.md`](RESULTS.md), 12 findings and the limits._

- **What:** `docs/RESULTS.md`: one page with the main findings, each with its number, source file and limits. It is the bridge to the report.
- STATUS, PLAN, DECISIONS, README and CLAUDE.md (new command) updated; steps marked done. The author commits.

## 5. Risks
| Risk | Answer |
| - | - |
| Runtimes vary per run and computer | Median of 5, ratios, CPU named; expansions are the main measure of work |
| Claims too strong for a 30-city graph | `RESULTS.md` lists limits: small graph, simplified traffic, weak h in time mode |
| Albanian wording | One file, author check at step 5 and again at step 10 |
| Data changed later | One command rebuilds everything; story tests catch lost cases |
| Charts eat report time | Six charts and five maps, no more; the report can use fewer |

## 6. Review log
- **Cycle 1 (draft against spec and decisions):**
  - `run_all` + median (the obvious design) gives biased runtimes → shared view, step 1
  - a bar chart of expansions would be unreadable or misleading → dots on a log axis
  - runtime mixed into the summary would change it at every run → own file
  - kaleido would need Chrome → matplotlib, already decided
- **Cycle 2 (example rules run on the real data):**
  - the spec's BFS rule picks a pair where BFS uses as many roads as A\* → "strictly fewer"
  - cases tie with their reverse → fixed tie rule
  - "average extra cost" is ambiguous (6.9% or 18.6%) → both, named
  - added case 5; without it no example shows when GBFS is *useful*, which the conclusion needs
- **Cycle 3 (efficiency and order):**
  - one shared view and one h per goal: 14 s → 8 s
  - no multiprocessing, no cache, no resume: a full run is too short to need them
  - traffic chart dropped (0, 0, 108, 108 is a table)
  - labels moved before charts and tables, so wording is checked before it is drawn 11 times
- **Final reread:** wrong decision number for the `report` group; case 1's steps had no output file; maps for cases 3 and 5 were undefined; the wording check no longer blocks the next steps.
- **Not verified:** how the charts look and the Albanian wording; steps 5, 9 and 10 settle them.
