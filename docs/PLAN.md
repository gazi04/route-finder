# Plan

Deadline: **2027-01-15** (submission). Phases from spec §12; run `pytest` after each and update `STATUS.md`.

## Phases

Detailed plans: phases 1–3 (the Python core) in [`IMPLEMENTATION.md`](IMPLEMENTATION.md); Phase 4 (basic UI) in [`PHASE4_UI.md`](PHASE4_UI.md); Phase 5 (full UI) in [`PHASE5_UI.md`](PHASE5_UI.md); Phase 6 (experiments) in [`PHASE6_EXPERIMENTS.md`](PHASE6_EXPERIMENTS.md). Phases 1–4 done 2026-12-22, Phases 5 and 6 done 2026-12-23.


1. ✅ **Data + graph** — `cities.json`, `roads.json`, loader, haversine, km placeholders + warning, `km >= haversine` assert, connectivity. Tests.
2. ✅ **Algorithms** — BFS, GBFS, A\*, RBFS returning `SearchResult` with traces. Tests vs Dijkstra.
3. ✅ **Costs** — distance/time modes, traffic scenarios, closures, heuristics. Admissibility tests.
4. ✅ **Basic UI** — sidebar, map with routes, results for one algorithm.
5. ✅ **Full UI** — "All" comparison, table, charts, explored/frontier colouring, step slider, explanation box.
6. ✅ **Experiments** — CSV, summaries, PNG charts, interesting cases.
7. ⏭ **Polish** (next) — English README, pinned `requirements.txt`, final test run.

## Timeline

| Dates                     | Work                                                   |
| ------------------------- | ------------------------------------------------------ |
| 2026-12-21 – 2026-12-27   | Phases 1–3 (done 2026-12-22)                           |
| 2026-12-28 – 2027-01-03   | Phases 4–5 (done 2026-12-23, ahead of plan)   |
| 2027-01-04 – 2027-01-07   | Phase 6 (done 2026-12-23, ahead of plan) + author reviews road data (`roads_review.md`, base_traffic)                 |
| 2027-01-08 – 2027-01-13   | Claude drafts `.docx` report from experiment results; author reviews |
| 2027-01-14                | Final check, optional deploy, presentation prep        |
| 2027-01-15                | Submit                                                 |

## Next step

**Phase 7: polish** (README, pinned `requirements.txt`, final test run). Then the Albanian `.docx` report, starting from [`RESULTS.md`](RESULTS.md) and `results/report/`.

**Open for the author, before the report:** look at the charts, maps and `tables.docx` in `results/report/` (once in Word).

**Open for the author:** check the rest of the Albanian wording (the configuration names are settled, D-047) in `src/kosovo_route_finder/report_labels.py` (easiest to read in `results/report/tables.docx`), before the report.

**Open for the author:** the demo checklist in [`PHASE5_UI.md`](PHASE5_UI.md) step 9, with Wi-Fi off. Postponed on 2026-12-23. Do it before the presentation prep (2027-01-14) at the latest.

## Risks

- **Report weighs most in grading (D-011).** Leave enough time for the report; don't over-polish the UI.
- **Data online step.** `tools/fetch_roads.py --fetch` needs network access once (OSRM demo server). If the server is down or rate-limited, it stops after retries; the cache keeps the progress, a rerun fetches only what is missing, and placeholders keep the code working meanwhile.
- **Road data review.** Real km arrived 2026-12-22 (D-036); GBFS gaps are now clear (up to +122%). Accepted as it is (D-038); the alternatives' `base_traffic` (D-024) is optional. Re-run `pytest -m story` after any data change.
- **Single-link cities** (Leposaviq, Zubin Potok via Mitrovicë; Dragash via Prizren; Han i Elezit via Kaçanik) — one closure disconnects them. Useful for "no path" tests; UI must handle it.
- **RBFS recursion** — set a safe recursion limit; graph is ~30 nodes so depth is bounded by path length.
- **Streamlit Cloud deploy (optional, 2027-01-14).** `.streamlit/config.toml` sets `server.address = "localhost"` (Phase 4 step 7: local only, no public-IP lookup). Check it doesn't block the hosted app; remove the line for the deploy if it does.
