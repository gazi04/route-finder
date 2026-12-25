# Report outline

_Status: **approved by the author, 2026-12-24** (D-049). The Word file exists with cover, headings and sources; no chapter text is written yet._

**The report is `Raporti.docx` in the repo root (2026-12-24).** It is now the master copy, and the author edits it too: change it in place, never regenerate it, and read the current file first.
- Use its styles: `Heading 1`–`3` (numbered automatically), `Normal`, `Caption`, `Reference` (numbered [1], [2] … automatically).
- Each source has a bookmark, `ref_1` to `ref_12`, for cross-references. Order them by first citation at the end.
- The table of contents is a Word field: after changes, right-click → Update Field.
- Placeholders in [brackets] on the cover are for the author.

The report is a Word file (`.docx`, D-009) in **Albanian** (D-008), drafted by Claude and reviewed by the author (D-010). It is graded most (D-011). Planned for 2027-01-08 to 2027-01-13. The chapters follow spec §14.

**Main idea:** GBFS is in the official title, so it gets the most space: the longest part of chapter 2 and the lead in chapter 5. Chapter 5 is the heart of the report.

Files named below are in `kosovo-route-finder/results/report/`, unless a path is given. Findings are numbered as in `RESULTS.md`.

**Writing order (author, 2026-12-24):** chapters 1 to 6 in order, one at a time, each reviewed by the author before the next. The abstract is written last. Chapter 7 grows along the way, as sources are cited.

## Abstrakti
At the front of the report, before chapter 1, but written last.

## 1. Hyrje
- 1.1 Përshkrimi i problemit
- 1.2 Qëllimi dhe objektivat
- 1.3 Struktura e punimit

## 2. Baza teorike
- 2.1 Problemi i kërkimit: gjendjet, veprimet, kostoja
- 2.2 Kërkimi i painformuar: BFS
- 2.3 Funksioni heuristik: pranueshmëria dhe konsistenca
- 2.4 **Greedy Best-First Search**: ideja, pseudokodi, vetitë, shembull (the longest part)
- 2.5 A\*
- 2.6 RBFS
- 2.7 Krahasimi teorik i algoritmeve (table; spec §1)

## 3. Modelimi i problemit
- 3.1 Qytetet dhe rrugët si graf (30 cities, 57 roads)
- 3.2 Burimi i të dhënave (`DATA.md`)
- 3.3 Kostot: distanca dhe koha
- 3.4 Skenarët e trafikut dhe mbyllja e rrugëve
- 3.5 Heuristikat e përdorura dhe pranueshmëria e tyre

## 4. Implementimi
- 4.1 Teknologjitë dhe arkitektura (diagram, still to be made)
- 4.2 Implementimi i algoritmeve (GBFS code; the RBFS fixes, D-031)
- 4.3 Aplikacioni (3 images in `kosovo-route-finder/screenshots/`)
- 4.4 Testimi

## 5. Rezultatet dhe analiza
| Subchapter | Material | Findings |
| - | - | - |
| 5.1 Metodologjia e eksperimenteve | 13,920 searches, 5 runs each | – |
| 5.2 Cilësia e rrugëve: sa shpesh gabon GBFS | `non_optimal.png`, `extra_cost.png` | 1, 2, 3, 6, 9 |
| 5.3 Puna e kryer: qytetet e zgjeruara dhe koha e ekzekutimit | `expansions.png`, `expansions_by_hops.png`, `runtime.png` | 7, 12 |
| 5.4 Memoria | `memory_by_hops.png` | 8 |
| 5.5 Ndikimi i trafikut | traffic table in `tables.docx` | 4, 5 |
| 5.6 Shembuj konkretë | the five `map_*.png` | 2, 5, 7, 9, 10 |
| 5.7 Diskutimi dhe kufizimet | "Limits" in `RESULTS.md` | 11 |

## 6. Përfundimi
- 6.1 Përmbledhja e rezultateve
- 6.2 Kur ia vlen të përdoret GBFS (finding 10)
- 6.3 Puna në të ardhmen

## 7. Literatura
No subchapters. The sources, collected 2026-12-24:

**Textbook:** Russell, S. and Norvig, P. (2010). *Artificial Intelligence: A Modern Approach*, 3rd ed. Pearson / Prentice Hall. The author has it as a PDF outside the repo (the path is in Claude's memory). **PDF page = printed page + 20.** Cite the printed page.

| Topic | Section | Printed pages |
| - | - | - |
| Problem definition | 3.1 | 64–69 |
| Measuring algorithms | 3.3.2 | 80 |
| BFS | 3.4.1 | 81–83 |
| GBFS | 3.5.1 | 92–93 |
| A\*, admissibility, consistency | 3.5.2 | 93–98 |
| RBFS (pseudocode: Fig. 3.26, p. 99) | 3.5.3 | 99–101 |
| Heuristic functions | 3.6 | 102–107 |

**Papers**, as PDFs in `literature/`. Git ignores that folder, because the papers are copyrighted and the repo is public.

| Source | File | Use in |
| - | - | - |
| Hart, Nilsson, Raphael (1968). A Formal Basis for the Heuristic Determination of Minimum Cost Paths. *IEEE Trans. Systems Science and Cybernetics* 4(2) | `a-formal-basis-for-…` (scan, no text layer) | 2.5 |
| Doran, Michie (1966). Experiments with the Graph Traverser program. *Proc. Royal Society A* 294, 235–259 | `experiments-with-…` | 2.4: roots of GBFS |
| Dechter, Pearl (1985). Generalized Best-First Search Strategies and the Optimality of A\*. *Journal of the ACM* 32(3), 505–536 | `generalized-best-first-…` | 2.5, briefly |
| Korf (1992). Linear-Space Best-First Search: Summary of Results. *AAAI-92*, 533–538 | `linear-space-best-first-search-summary-…` | 2.6 |
| Korf (1996). Artificial Intelligence Search Algorithms. UCLA | `artificial-intelligence-search-algorithms.pdf` (text can't be extracted; read it as images) | 2.2–2.7, 3.5: p. 12 says airline distance is a lower bound on road distance. It calls GBFS "pure heuristic search" (pp. 12–13) |
| Wilt, Thayer, Ruml (2010). A Comparison of Greedy Search Algorithms. *SoCS 2010* | `a-comparison-of-…` | 2.4, 5.7 |
| Heusner, Keller, Helmert (2017). Understanding the Search Behaviour of Greedy Best-First Search. *SoCS 2017* | `understanding-the-…` | 2.4 |
| Bast et al. (2015). Route Planning in Transportation Networks. arXiv:1504.05140 | `route-planning-…` | 1.1 |
| Luxen, Vetter (2011). Real-time routing with OpenStreetMap data. *ACM SIGSPATIAL GIS '11* | `real-time-routing-…` | 3.2: OSRM |

- **Don't use** `linear-space-best-first-diagnosis-search(patrick-rodler).pdf`: it is about fault diagnosis.
- **Also credit** OpenStreetMap, OSRM and geoBoundaries (`DATA.md`). Optional paper: Runfola et al. (2020) on geoBoundaries.
- **Reading so far:** key parts only. Read the cited passage again before citing it.

## Why this order
- **2.3 comes before GBFS**, because GBFS can't be explained without the heuristic.
- **2.7 is theory, 5.2–5.5 are measurements**, so chapter 5 can show where practice matches theory.

## Reminders for the text
- *Trafik i rënduar* must be explained once as rush hour (D-047).
- Always say which average of the extra cost is meant: all pairs, or only the worse routes (`RESULTS.md`, Limits).

## Open for the author
- [ ] Does UKZ have a template, a page limit, a citation style or a minimum number of sources? This can change the structure.
- [x] Outline approved (2026-12-24).

Until the UKZ rules are known, Claude's proposed defaults apply: A4, Times New Roman 12, line spacing 1.5, numbered citations like [1] (IEEE style).
