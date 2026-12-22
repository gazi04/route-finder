# Plan

Deadline: **2027-01-15** (submission). Phases from spec §12; run `pytest` after each and update `STATUS.md`.

## Phases

Detailed plan for phases 1–3 (the Python core): [`IMPLEMENTATION.md`](IMPLEMENTATION.md).


1. **Data + graph** — `cities.json`, `roads.json`, loader, haversine, km placeholders + warning, `km >= haversine` assert, connectivity. Tests.
2. **Algorithms** — BFS, GBFS, A\*, RBFS returning `SearchResult` with traces. Tests vs Dijkstra.
3. **Costs** — distance/time modes, traffic scenarios, closures, heuristics. Admissibility tests.
4. **Basic UI** — sidebar, map with routes, results for one algorithm.
5. **Full UI** — "All" comparison, table, charts, explored/frontier colouring, step slider, explanation box.
6. **Experiments** — CSV, summaries, PNG charts, interesting cases.
7. **Polish** — English README, pinned `requirements.txt`, final test run.

## Timeline

| Dates                     | Work                                                   |
| ------------------------- | ------------------------------------------------------ |
| 2026-12-21 – 2026-12-27   | Phases 1–3                                             |
| 2026-12-28 – 2027-01-03   | Phases 4–5                                             |
| 2027-01-04 – 2027-01-07   | Phase 6 + author reviews road data (`roads_review.md`, base_traffic)                 |
| 2027-01-08 – 2027-01-13   | Claude drafts `.docx` report from experiment results; author reviews |
| 2027-01-14                | Final check, optional deploy, presentation prep        |
| 2027-01-15                | Submit                                                 |

## Next step

**Phase 4: basic UI** (`app.py`, `viz.py`): sidebar (start, goal, algorithm, mode, scenario, closures), offline Plotly map with the route, results for one algorithm. It calls only `search.run_search` / `run_all`. Choices are in D-039: geoBoundaries border (one download, then offline), real road shapes, closure labels with ref + km, `AppTest` smoke tests. The core (`IMPLEMENTATION.md` steps 1–10) is done. Road data is final (D-038).

## Risks

- **Report weighs most in grading (D-011).** Leave enough time for the report; don't over-polish the UI.
- **Data online step.** `tools/fetch_roads.py --fetch` needs network access once (OSRM demo server). If the server is down or rate-limited, it stops after retries; the cache keeps the progress, a rerun fetches only what is missing, and placeholders keep the code working meanwhile.
- **Road data review.** Real km arrived 2026-12-22 (D-036); GBFS gaps are now clear (up to +122%). Accepted as it is (D-038); the alternatives' `base_traffic` (D-024) is optional. Re-run `pytest -m story` after any data change.
- **kaleido needs Chrome** (v1+) for PNG export — may fail offline. matplotlib is the fallback.
- **Single-link cities** (Leposaviq, Zubin Potok via Mitrovicë; Dragash via Prizren; Han i Elezit via Kaçanik) — one closure disconnects them. Useful for "no path" tests; UI must handle it.
- **RBFS recursion** — set a safe recursion limit; graph is ~30 nodes so depth is bounded by path length.
