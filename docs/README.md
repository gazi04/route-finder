# docs/ — project memory

This directory is the project's long-term memory. Every Claude Code session reads it before working and updates it after.

| File                           | Holds                                                                  | Update when                                    |
| ------------------------------ | ---------------------------------------------------------------------- | ---------------------------------------------- |
| `Kosovo-route-finder-spec.md`  | Original spec, the source of truth for requirements                   | Only when the author changes requirements      |
| `STATUS.md`                    | Current state: what exists, which phase, test status, known issues    | End of every work session / phase              |
| `PLAN.md`                      | Build phases, timeline, next steps, risks                              | Plans change, a phase starts or finishes       |
| `IMPLEMENTATION.md`            | Approved, detailed implementation plan for the Python core (done)     | A step is done, or the design changes          |
| `PHASE4_UI.md`                 | Phase 4 (basic UI) plan and build log, verification (done)             | A Phase 4 step is done, or the plan changes    |
| `PHASE5_UI.md`                 | Phase 5 (full UI) plan and build log: replay, comparison, charts (done) | A Phase 5 step is done, or the plan changes |
| `PHASE6_EXPERIMENTS.md`       | Phase 6 (experiments) plan: all-pairs run, summaries, example cases, report charts and tables (done) | A Phase 6 step is done, or the plan changes |
| `PHASE7_POLISH.md`             | Phase 7 (polish) plan: README, requirements, clean install, final check (done) | A Phase 7 step is done, or the plan changes |
| `RESULTS.md`                   | The experiments' findings with numbers, sources and limits: the basis for the report | The experiments are rerun with other results |
| `REPORT_OUTLINE.md`            | Approved outline of the Albanian report: chapters, subchapters, the material for each, and the sources with page numbers | The outline changes, or the report is written |
| `REPORT_CHECK.md`              | Record of the report check: sources, pages, numbers, fixes and what was not checked | The report text changes and is checked again |
| `DATA.md`                      | Data model and road pipeline: cities, roads, OSRM tool, dedup, parallel roads | Data sources, schema or filters change   |
| `DECISIONS.md`                 | Decision log: what was chosen, why, alternatives rejected, open items  | Any choice made (or deferred) with the author  |

Rules:

- Spec says _what_ to build; `DECISIONS.md` records where we deviate from it or fill its gaps. A decision in `DECISIONS.md` overrides the spec.
- Write dates as absolute (`2026-12-21`), never "today" / "next week".
- Keep entries short and factual. Delete stale info instead of piling on.
