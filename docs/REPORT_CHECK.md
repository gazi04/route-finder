# Report check

_Check of `Raporti.docx`, 2026-12-25. If the text changes, check the changed sentences again._

**Method.** For each citation, the sentence was compared with the passage on the cited page (textbook, papers, lecture slides; Korf 1996 and Hart 1968 as page images). For numbers, a script recomputed 58 statements from the raw results and the project data and looked for the exact words in the report; tables 5.1–5.4 were compared with the CSV files (0 differences). Long textbook pages were searched for the passage and the text around it was read, not the whole page.

## By chapter

| Chapter | Sources checked | Numbers checked | Found and fixed |
| - | - | - | - |
| Abstract | no citations | 13,920 searches; 3.5 / 6.4–10.0 expansions; 33.1–48.5% | 2026-12-26, style review: 1 edit, no numbers changed |
| 1 | L4 slides 2–3; L5 slide 11; R&N 68, 92–93; Bast p. 1 (abstract) | Viti → Gjakovë, both routes; 30, 57, 870 | 2026-12-26, style review: *rrugë* → *shteg* where a whole route is meant, 6 style edits. Changed sentences checked again (R&N 92–93); no numbers changed |
| 2 | L4 s. 4–5; L5 s. 11–12, 14, 17–18; R&N 66–69, 75–84, 92–101, 104; Korf 1996 p. 6, 11–13, 16–17; Hart 100–102, 104; Doran & Michie 238–240; Wilt 130; Heusner 47–48; Dechter & Pearl 505; Korf 1992 533–536 | example Malishevë → Prizren against the recorded steps of all four algorithms | Korf's *pure heuristic search* is not the same variant as ours: it updates a path when a shorter one is found later. A\* completeness now cites p. 93. The exception for ties at f = C\* was missing. "Kostoja e rrugës" → "kostoja e shtegut". 2026-12-26, style review: two more *rrugë* → *shteg*; BFS finds the fewest edges because it expands level by level, not because of its goal test; the expectations in 2.7 are now worded as possible, not certain (by `experiments.csv`, GBFS expands more cities than BFS on 7 pairs and than A\* on 1) |
| 3 | Luxen & Vetter 513–514; Bast p. 5, 16; R&N 95; geoBoundaries and OpenStreetMap sites open | roads, pairs, lengths, ratio to the straight line, traffic levels, h / optimal cost | OSM refs are N and R only (M removed); road ids are not numbers. 2026-12-26, style review: optimality now follows from the proofs, not from the tests; "viziton" → "zgjeron". Network numbers and Bast p. 5 checked again, no numbers changed |
| 4 | R&N 99; Korf 1992 535; L5 s. 20 | 498 + 26 tests and 100% coverage, rerun 2026-12-25 | wording only. 2026-12-26, style review: NetworkX has ready-made graph algorithms, not all four of ours; "vlera më e mirë" → "vlera më e vogël f" (RBFS). Test counts, the step in figure 4.2 and code 4.1 checked again, no numbers changed |
| 5 | Korf 1992 536; R&N 108; Bast p. 5 | all tables, all averages in the text, the five cases | "Most GBFS errors are small" was not true for ≤ 10%; now: 66–79% of the non-optimal routes cost at most 25% extra. A list of "two reasons" that held one. 2026-12-26, style review, checked against the CSV files: errors keep growing with distance only in rush hour (elsewhere they level off at about 4 roads, 8.5–10.8%); runtime grows with the expansions only for the heuristic algorithms (BFS: 2.7× the expansions of GBFS, 1.1× the median time; the reason given, its plain FIFO queue, is marked as likely, not measured); 32 pairs need over 1,000 RBFS expansions in rush hour |
| 6 | Wilt 130; Bast p. 5–6, 24 | ranges against chapter 5 | the bound of weighted A\* needs w ≥ 1; "half to two thirds" → 46–65%. 2026-12-26, style review: wording only |
| 7 | six DOIs on Crossref; Bast on arXiv; Korf 1996 on its title page; lectures 4 and 5 by the dates on their last slides (18 and 25 November 2026) | – | all 14 sources cited, in order of first use |

### Hart 1968 and Heusner 2017, passage by passage

| Claim in chapter 2 | Page | What the page says | Result |
| - | - | - | - |
| Hart, Nilsson and Raphael presented A\* in 1968 | Hart 100–102 | 100: title, authors, July 1968; 101: "presents a general algorithm" for a minimum cost path; 102: "Search Algorithm A\*", steps 1–4, f = g + h | supported |
| Consistency, shown with cities, roads and airline distance | Hart 104 | "A Consistency Assumption", formula (5), the cities and roads example | supported |
| An expanded node never needs to be expanded again | Hart 104 | "A\* need never reopen a closed node", under the consistency assumption | supported |
| Later papers cite Doran and Michie (1966) for GBFS | Heusner 47 | "greedy best-first search (Doran and Michie 1966)" | supported |
| No guarantee of solution quality | Heusner 48 | "no guarantee of optimality (or any other quality guarantee)" | supported |
| Plateaus (equal h) and local minima, where the heuristic's guidance fails | Heusner 48 | "heuristic plateaus or local minima where the guidance provided by the heuristic fails"; "a set of states with identical heuristic value" | supported |

## Whole report
- 14 sources; every citation number points to the right source; every cross-reference has a target.
- Contents, list of figures (17) and list of tables (16): page numbers match the LibreOffice layout (42 pages).
- Terms: no *itinerar*, no *distanca ajrore*; decimal comma everywhere in the text.
- Spell check of the report text with LibreOffice's Albanian dictionary: 238 of 1,870 distinct words are unknown to it. Most are names, English words and technical terms (*heuristikë*, *rizgjerime*); some are ordinary words it lacks (*destinacion*, *domosdoshmërisht*, *gjeneruara*, *fundëm*). The list was read by eye and no typing error was seen, but these words were not confirmed in another dictionary.

## Not checked
- **Microsoft Word:** the layout was checked only in LibreOffice.
- **Style of the Albanian:** a dictionary can't judge it; the author should read it.
- **UKZ's rules** for the report are still unknown.
