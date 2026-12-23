# Plan

Deadline: **2027-01-15** (submission). Phases from spec §12; run `pytest` after each and update `STATUS.md`.

## Phases

Detailed plans: phases 1–3 (the Python core) in [`IMPLEMENTATION.md`](IMPLEMENTATION.md); Phase 4 (basic UI) in [`PHASE4_UI.md`](PHASE4_UI.md). Phases 1–4 done 2026-12-22.


1. ✅ **Data + graph** — `cities.json`, `roads.json`, loader, haversine, km placeholders + warning, `km >= haversine` assert, connectivity. Tests.
2. ✅ **Algorithms** — BFS, GBFS, A\*, RBFS returning `SearchResult` with traces. Tests vs Dijkstra.
3. ✅ **Costs** — distance/time modes, traffic scenarios, closures, heuristics. Admissibility tests.
4. ✅ **Basic UI** — sidebar, map with routes, results for one algorithm.
5. ⏭ **Full UI** (next) — "All" comparison, table, charts, explored/frontier colouring, step slider, explanation box.
6. **Experiments** — CSV, summaries, PNG charts, interesting cases.
7. **Polish** — English README, pinned `requirements.txt`, final test run.

## Timeline

| Dates                     | Work                                                   |
| ------------------------- | ------------------------------------------------------ |
| 2026-12-21 – 2026-12-27   | Phases 1–3 (done 2026-12-22)                           |
| 2026-12-28 – 2027-01-03   | Phases 4–5 (Phase 4 done 2026-12-22, ahead of plan)   |
| 2027-01-04 – 2027-01-07   | Phase 6 + author reviews road data (`roads_review.md`, base_traffic)                 |
| 2027-01-08 – 2027-01-13   | Claude drafts `.docx` report from experiment results; author reviews |
| 2027-01-14                | Final check, optional deploy, presentation prep        |
| 2027-01-15                | Submit                                                 |

## Next step

**Phase 5: full UI** (spec §7): the "All" comparison, the comparison table and bar charts, explored/frontier colouring with the step slider, and the explanation box. First write a reviewed plan, like `PHASE4_UI.md`. Phase 4 already left the hooks for it (`PHASE4_UI.md` §4): `build_map(routes=…)` takes several routes, and a `step` argument and `cached_run_all` are planned. Phase 4 (basic UI) is done (2026-12-22).

Before Phase 5: the author commits Phase 4 ("read the git changes and group them").

## Risks

- **Report weighs most in grading (D-011).** Leave enough time for the report; don't over-polish the UI.
- **Data online step.** `tools/fetch_roads.py --fetch` needs network access once (OSRM demo server). If the server is down or rate-limited, it stops after retries; the cache keeps the progress, a rerun fetches only what is missing, and placeholders keep the code working meanwhile.
- **Road data review.** Real km arrived 2026-12-22 (D-036); GBFS gaps are now clear (up to +122%). Accepted as it is (D-038); the alternatives' `base_traffic` (D-024) is optional. Re-run `pytest -m story` after any data change.
- **kaleido needs Chrome** (v1+) for PNG export — may fail offline. matplotlib is the fallback.
- **Single-link cities** (Leposaviq, Zubin Potok via Mitrovicë; Dragash via Prizren; Han i Elezit via Kaçanik) — one closure disconnects them. Useful for "no path" tests; UI must handle it.
- **RBFS recursion** — set a safe recursion limit; graph is ~30 nodes so depth is bounded by path length.
- **Streamlit Cloud deploy (optional, 2027-01-14).** `.streamlit/config.toml` sets `server.address = "localhost"` (Phase 4 step 7: local only, no public-IP lookup). Check it doesn't block the hosted app; remove the line for the deploy if it does.
