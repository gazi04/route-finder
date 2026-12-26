# Plan

Deadline: **2027-01-15** (submission). Phases from spec §12; run `pytest` after each and update `STATUS.md`.

## Phases

Detailed plans: phases 1–3 (the Python core) in [`IMPLEMENTATION.md`](IMPLEMENTATION.md); Phase 4 (basic UI) in [`PHASE4_UI.md`](PHASE4_UI.md); Phase 5 (full UI) in [`PHASE5_UI.md`](PHASE5_UI.md); Phase 6 (experiments) in [`PHASE6_EXPERIMENTS.md`](PHASE6_EXPERIMENTS.md); Phase 7 (polish) in [`PHASE7_POLISH.md`](PHASE7_POLISH.md). Phases 1–4 done 2026-12-22, Phases 5 and 6 done 2026-12-23, Phase 7 done 2026-12-24.


1. ✅ **Data + graph** — `cities.json`, `roads.json`, loader, haversine, km placeholders + warning, `km >= haversine` assert, connectivity. Tests.
2. ✅ **Algorithms** — BFS, GBFS, A\*, RBFS returning `SearchResult` with traces. Tests vs Dijkstra.
3. ✅ **Costs** — distance/time modes, traffic scenarios, closures, heuristics. Admissibility tests.
4. ✅ **Basic UI** — sidebar, map with routes, results for one algorithm.
5. ✅ **Full UI** — "All" comparison, table, charts, explored/frontier colouring, step slider, explanation box.
6. ✅ **Experiments** — CSV, summaries, PNG charts, interesting cases.
7. ✅ **Polish** — English READMEs, pinned `requirements.txt`, clean install, final check.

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

**The author reviews `Raporti.docx`** (first full version 2026-12-25, D-053): the content and the Albanian wording of chapters 2 to 6 and the abstract, which were written without a separate approval for each subchapter. Then Claude applies the corrections in place.

**Open for the author, report:** open it once in Word and update the fields (Ctrl+A, F9); fill in the student's name on the cover; confirm the UKZ rules (template, page limit, citation style).

**Open for the author, before the report:** look at the charts, maps and `tables.docx` in `results/report/` (once in Word).

**Open for the author:** check the rest of the Albanian wording (the configuration names are settled, D-047) in `src/kosovo_route_finder/report_labels.py` (easiest to read in `results/report/tables.docx`), before the report.

**Open for the author:** the demo checklist in [`PHASE5_UI.md`](PHASE5_UI.md) step 9, with Wi-Fi off. Postponed on 2026-12-23. Do it before the presentation prep (2027-01-14) at the latest.

**Open for the author:** choose a licence for the public repo, or leave it without one (then others may read the code but not reuse it).

## Risks

- **Report weighs most in grading (D-011).** Leave enough time for the report; don't over-polish the UI.
- **Data online step.** `tools/fetch_roads.py --fetch` needs network access once (OSRM demo server). If the server is down or rate-limited, it stops after retries; the cache keeps the progress, a rerun fetches only what is missing, and placeholders keep the code working meanwhile.
- **Road data review.** Real km arrived 2026-12-22 (D-036); GBFS gaps are now clear (up to +122%). Accepted as it is (D-038); the alternatives' `base_traffic` (D-024) is optional. Re-run `pytest -m story` after any data change.
- **Single-link cities** (Leposaviq, Zubin Potok via Mitrovicë; Dragash via Prizren; Han i Elezit via Kaçanik) — one closure disconnects them. Useful for "no path" tests; UI must handle it.
- **RBFS recursion** — set a safe recursion limit; graph is ~30 nodes so depth is bounded by path length.
- **Streamlit Cloud deploy (optional, 2027-01-14).** `.streamlit/config.toml` sets `server.address = "localhost"` (Phase 4 step 7: local only, no public-IP lookup). Check it doesn't block the hosted app; remove the line for the deploy if it does. From Streamlit's docs (read 2026-12-24): it installs from `uv.lock` in the app's folder, before `requirements.txt`; it runs from the repo root, and a config next to the app is also read, though one page says it must be at the root. `server.address` isn't mentioned, so only a real deploy will show.
