# Phase 7 plan: polish

_Status: **done 2026-12-24, all steps** (planned and approved the same day). The author's items in §5 are open. Decision: D-048. 3 review cycles (log in §7)._

## Context
The code is finished (Phases 1–6) and committed. But someone who opens the project today finds an empty README and no `requirements.txt`, and nobody has checked that it installs outside the author's folder. Phase 7 makes the project ready to hand in: it can be understood, installed and run by a stranger, and it is proven to work one last time. The report comes next and is graded most (D-011), so this phase stays small.

## 1. What Phase 7 is and does
| Part | What it is | What it does |
| - | - | - |
| `requirements.txt` | Exact versions of the runtime packages, exported from `uv.lock` | `pip install -r requirements.txt` works, as the spec asks (§2, §11) |
| App README | English guide in `kosovo-route-finder/README.md` | Explains, installs, runs, tests, updates the data |
| Root README | About 15 lines at the repo root | The first page on GitHub |
| Screenshots | 3 PNG files of the app | For the README and the report's implementation chapter |
| Comment clean-up | Outdated "Phase N" and "later" notes in the code | The code reads as finished |
| Final check | Clean install, all tests, results compared | Proof that what is handed in works |

**Out of scope:** new features, package upgrades, the report, the Streamlit Cloud deploy (optional, 2027-01-14, D-007), CI.

**Fixed rules:** README in English (D-006); no behaviour change; the author commits (D-003).

## 2. Facts checked (they shape the design)
| Fact (2026-12-24) | Consequence |
| - | - |
| `README.md` is 0 bytes; `requirements.txt` was never exported, though STATUS says it is tracked | Steps 1 and 4 |
| `uv.lock` matches `pyproject.toml`. The export has only runtime packages, all with `==` | The command in CLAUDE.md is right; add `--locked` so it can never change the lock |
| The export contains `-e .`, and the code finds `data/` relative to `src/` (`config.DATA_DIR`) | Keep `-e .`: a normal install would lose `data/`. pip resolves it from the current folder, so the README must say `cd kosovo-route-finder` first |
| Streamlit Cloud reads `uv.lock` **before** `requirements.txt` in the app's folder ([docs](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)) | `requirements.txt` is for pip users and the spec, not for the Cloud. Correct D-007's note, `.gitignore` and CLAUDE.md |
| The Cloud runs from the repo root and says a subfolder app's config "must stay at the root", though a config next to the app is also read. It doesn't mention `server.address` | Record it in PLAN for the optional deploy; nothing to change now |
| The GitHub repo is public and has no root README. GitHub then shows `docs/README.md`, the memory index | Add a short root README |
| Newer Streamlit (1.69) and Plotly (7.3) exist | Don't upgrade: the map zoom (D-043) would need a new browser check |
| Tests take about 55 s, half of it `test_experiments.py` | Run that file and the rest side by side |
| Brave is installed, and `websockets` comes with Streamlit | Screenshots need no new package |
| No outdated TODOs. Outdated notes: `config.py:53`; "(Phase N)" in `display.py`, `mapdata.py`, `compare.py`, `.streamlit/config.toml`; O-07 in `DATA.md:29` | Steps 3 and 8 |

## 3. Files
| File | Change |
| - | - |
| `kosovo-route-finder/requirements.txt` | **new**, generated |
| `kosovo-route-finder/tests/test_requirements.py` | **new**: the export matches the lock |
| `kosovo-route-finder/README.md` | write (empty now) |
| `README.md` (repo root) | **new**, short |
| `kosovo-route-finder/screenshots/*.png` | **new**, 3 files |
| `config.py`, `display.py`, `mapdata.py`, `compare.py`, `.streamlit/config.toml` | comments only |
| `.gitignore`, `CLAUDE.md`, `docs/` | corrections, status |

## 4. Steps
Order: first what the README describes, then the README, then the proof on the finished files, then the docs that record it. For Claude this is about 10–15 minutes, mostly installs and tests.

### Step 0: Save the plan ✅ done 2026-12-24
Copy this file to `docs/PHASE7_POLISH.md` and add its row to the table in `docs/README.md`.

### Step 1: `requirements.txt` ✅ done 2026-12-24
_Result: 35 pinned packages and `-e .`._

- **What:** the pinned runtime packages.
- **Does:** lets anyone without uv install the same versions.
- **How**, from `kosovo-route-finder/`:
  ```bash
  uv export --locked --no-hashes --no-default-groups -o requirements.txt
  ```
  Never edit it by hand. Test, lint and report packages must not be in it.
- **Done when:** every line except `-e .` has `==`, and `streamlit`, `plotly` and `pandas` are there.

### Step 2: Test that it stays in step (`tests/test_requirements.py`) ✅ done 2026-12-24
_Result: both tests pass; a doctored version in a scratch copy fails._

- **What:** two small tests that read files only (no uv, no network).
- **Does:** fails when a package changes in `uv.lock` and the export is forgotten.
- **How:** read `uv.lock` with `tomllib` into name → version. Read the `name==version` lines, cutting off comments and `; markers`.
  1. `-e .` is there, and every other requirement has exactly the lock's version.
  2. The direct dependencies in `pyproject.toml` are all there; packages named in the `dev` and `report` groups are not.
- **Done when:** both pass, and changing one version by hand in a scratch copy makes the first fail.

### Step 3: Comment clean-up ✅ done 2026-12-24
_Result: comments and docstrings only._

- **What:** notes about build phases that mean nothing to a new reader.
- **How:** remove "(Phase N)" from the docstrings and the section comment; keep the D-numbers. `config.py:53`: "map routes now, experiment charts later" → "map routes, app charts and report charts". In `.streamlit/config.toml`, drop the phase numbers and point to PLAN for the deploy.
- **Leave:** pointers to `docs/` files (still valid), and `search.run_all` (used only by tests, but part of the facade, D-032).
- **Done when:** `git diff` shows only comments and docstrings; ruff and pyrefly are clean.

### Step 4: App README (`kosovo-route-finder/README.md`) ✅ done 2026-12-24
_Result: as planned._

- **What:** the main guide, in English, about one screen per part.
- **Does:** takes a reader from "what is this?" to a running app.
- **How**, in this order:
  1. **Title, two sentences, one screenshot** (step 6 adds the files).
  2. **The four algorithms:** a table with what each uses, whether it is optimal, and its point (spec §1).
  3. **Install and run**, with `cd kosovo-route-finder` first:
     - uv: `uv sync`, `uv run streamlit run app.py`
     - pip, Python 3.13: `python3.13 -m venv .venv`, activate (Linux/macOS and Windows lines), `pip install -r requirements.txt`, `streamlit run app.py`
     - Opens on `http://localhost:8501`. Installing needs the internet; the app doesn't.
  4. **Using the app:** inputs, Search, step replay, "All".
  5. **Main results:** four or five numbers from `docs/RESULTS.md`, with a link. No second copy of the tables.
  6. **Tests and experiments:** `uv run pytest`, `uv run pytest -m story`, `uv run python -m kosovo_route_finder.experiments` (overwrites `results/`).
  7. **Data:** where cities, roads and border come from; how to check and change them (`data/roads_review.md`, `tools/fetch_roads.py`, and `data/road_overrides.json`, which doesn't exist until you create it); then rerun tests, story tests and experiments.
  8. **Project layout:** a short folder tree.
  9. **Limits:** small graph, simple traffic model, RBFS can't prove "no route".
  10. **Deploy (optional):** three lines, marked "not tested yet".
  11. **Credits:** OpenStreetMap contributors (ODbL), OSRM, geoBoundaries (CC BY-SA 2.0), Russell & Norvig.
- **Done when:** every command and link in it was tried (step 6).

### Step 5: Root README (`README.md`) ✅ done 2026-12-24
_Result: as planned._

- **What / does:** the GitHub front page: two sentences, one screenshot, the uv run commands, links to the app README, `docs/RESULTS.md` and `docs/`. Nothing else, so there is only one full guide.

### Step 6: Clean install, screenshots, offline check (one run) ✅ done 2026-12-24
_Result: pip and uv installs both work. No Python or JavaScript errors, and the browser contacted only localhost. The README's steps for changing road data were tried too. Two screenshots were retaken because they cut off the step note and the table header._

- **What:** the project installed the way a stranger would, in an empty folder.
- **Does:** proves the README, `requirements.txt` and the committed file list; the same run makes the screenshots.
- **How:**
  1. Copy only files git would hand over (`git ls-files -co --exclude-standard`) into the session's scratch folder. A forgotten file shows up here.
  2. Follow the README's pip commands there, with real `pip`. Python 3.13 is only in uv's folder on this computer, so get its path from `uv python find --system 3.13` (without `--system` it returns the project's own `.venv`).
     At the same time, in a second copy, try the uv way: `uv sync --locked`, then `uv run pytest tests/test_package.py tests/test_requirements.py tests/test_data.py`.
  3. Start `streamlit run app.py --server.headless true` on a free port. Keep its process id, and stop only that process at the end.
  4. A scratch script drives headless Brave over its DevTools port, with every address except localhost blocked. It takes 3 shots of 1600 px width, with a real search in each:
     - `replay.png`: Prishtinë → Klinë, GBFS, distance, a middle step (GBFS's worst case, `RESULTS.md` finding 2)
     - `compare_map.png`: the same cities with "All"
     - `compare_table.png`: its table, charts and explanation
  5. Look at all three. Save them to `kosovo-route-finder/screenshots/`.
  6. Check that each relative link in both READMEs points to a file.
- **Done when:** the app runs with no Python or JavaScript error, and the screenshots show 152.4 km for GBFS and 69.6 km for A\*.
- **Not covered:** the browser is offline here, the Streamlit server isn't. The author's demo run with Wi-Fi off covers that (§5).
- **If the pip install fails:** fix the cause in `pyproject.toml` or the README, export again, repeat.

### Step 7: Final check ✅ done 2026-12-24
_Result: 498 tests and 26 story checks pass, coverage 100%, ruff and pyrefly clean. 8 CSV files are identical; `runtime.csv` was not compared. The spec check is in §8._

Four independent jobs side by side, on the finished files:
```bash
# 1: lint, format, types, story tests
uv run ruff check . && uv run ruff format --check . && uv run pyrefly check && uv run pytest -m story -p no:cacheprovider
# 2 and 3: the test suite in two halves, each with its own coverage file
COVERAGE_FILE=.coverage.a uv run pytest --cov --cov-report= -p no:cacheprovider tests/test_experiments.py
COVERAGE_FILE=.coverage.b uv run pytest --cov --cov-report= -p no:cacheprovider --ignore=tests/test_experiments.py
# 4: the experiments again, into the scratch folder (the timings are thrown away)
uv run python -m kosovo_route_finder.experiments --repeats 1 --no-report --out <scratch>/results
```
Then `uv run coverage combine && uv run coverage report --fail-under=100`.

Then **the results are still right:** compare job 4's files with `results/`. All CSV files must be equal except `runtime.csv` and the `runtime_ms` column. The tracked files stay untouched.

Last, **the spec check:** go through spec §2–§11 once and note for each part "done" or the decision that changed it (for example Albanian UI → D-006, search only on the button → D-040). A real gap goes to the author, not into this phase.

- **If something fails:** fix it, then repeat the jobs it touches; after a change to `app.py`, `viz.py` or `mapview.py`, also repeat step 6.
- **Done when:** all of it passes and the spec check has no unexplained gap. Step 8 records the numbers.

### Step 8: Docs ✅ done 2026-12-24
_Result: as planned._

- `DECISIONS.md`: **D-048**, the Phase 7 choices: two READMEs, no upgrades, `requirements.txt` for pip users. Add a correction note to D-007.
- `STATUS.md`: line 20 (now true), line 21 (Phases 5–6 are committed), phase table, test count, and the result of the spec check.
- This plan: mark the steps done, with their results.
- `PLAN.md`: Phase 7 done, next step the report; add the Cloud facts of §2 to the deploy risk.
- `DATA.md:29` (the pairs are final, D-045), `.gitignore` comment, `CLAUDE.md` (export command, READMEs, new test).

## 5. Left for the author
- [ ] Demo checklist, Wi-Fi off (`PHASE5_UI.md` step 9), by 2027-01-14
- [ ] Albanian wording, charts and maps in `results/report/`; open `tables.docx` in Word. **Before the report draft (2027-01-08)**
- [ ] Read both READMEs, commit, and push: `main` has no upstream branch set on this computer, so check that GitHub is up to date
- [ ] Decide on a licence. Without one, others may read the public code but not reuse it

**Suggested commits:** 🔧 requirements + test · 💡 comments · 📝 READMEs + screenshots · 📝 docs

## 6. Risks
| Risk | Answer |
| - | - |
| pip fails where uv works | Step 6 uses real pip, not uv |
| README and code drift apart | It links to `RESULTS.md` and has few numbers |
| Polish eats report time | Fixed scope above; no features, no upgrades |
| Screenshots go stale | Three only, from one query |

## 7. Review log
- **Cycle 1 (claims run against the project):**
  - the example cities, their km and the export's contents are confirmed
  - docs came before the final check but needed its numbers → swapped
  - nothing compared the result with the spec → spec check in step 7
  - "offline check" promised too much → the uncovered part is named
- **Cycle 2 (every command and path checked):**
  - `uv python find 3.13` returns the project's `.venv` → `--system`
  - only the pip way was tested → a second copy tests the uv way
  - `road_overrides.json` doesn't exist → the README says so
- **Cycle 3 (efficiency and order):**
  - clean install, browser check and screenshots share one run
  - tests split in two halves; the experiments run beside them, because their timings are not kept
  - no upgrades, no CI, no second full README
- **Not verified:** the pip install itself and the app on Streamlit Cloud. Step 6 settles the first; the second waits for the optional deploy.

## 8. Spec check (2026-12-24)
| Spec part | State |
| - | - |
| §2 Tech stack, offline, pinned requirements | done; Python 3.13 and uv (D-005) |
| §3 Structure | done; a package under `src/` (D-004), more modules |
| §4 Data | done; roads from OSRM instead of Google Maps (D-021), up to 3 parallel roads (D-022), coordinates approved (D-020) |
| §5 Costs, traffic, closures, heuristics | done |
| §6 Algorithms, results, trace | done; the RBFS limit is an extra (D-031) |
| §7 User interface | done; English (D-006), results change only on Search (D-040), caching with `cache_resource` (D-039) |
| §8 Experiments | done; matplotlib charts (D-025), 5 cases (D-046) |
| §9 Tests | done |
| §10 Code quality | done |
| §11 README | done; English (D-006). The Streamlit Cloud part is written but not tried (D-007) |

No open gaps.
