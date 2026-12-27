# Experiment results

_Run of 2026-12-23 (Phase 6). The main findings for the report, each with its number, source and limits. If the data or code changes, rerun the experiments and update this page._

**What was run:** 4 algorithms × 870 ordered city pairs × 4 configurations = 13,920 searches, each 5 times. 30 cities, 57 roads. Command: `uv run python -m kosovo_route_finder.experiments` (from `kosovo-route-finder/`). Files are in `kosovo-route-finder/results/`; pictures and Albanian tables are in `results/report/`.

**In one sentence:** GBFS does the least work but often misses the best route; A\* always finds it for 2 to 3 times the work; RBFS finds the same routes with a little less memory but far more repeated work.

## Main numbers

| Configuration | GBFS not optimal | GBFS extra cost, all pairs / only the worse ones | Largest | GBFS expands | A\* expands | RBFS expands (median) | BFS expands |
| - | - | - | - | - | - | - | - |
| Distance | 37.0% | 6.9% / 18.6% | 119.0% | 3.5 | 6.4 | 33.8 (9) | 9.5 |
| Time, no traffic | 33.1% | 7.1% / 21.5% | 122.4% | 3.5 | 8.5 | 119.2 (14) | 9.5 |
| Time, normal | 42.4% | 6.5% / 15.4% | 85.3% | 3.5 | 9.2 | 133.1 (17) | 9.5 |
| Time, rush hour | 48.5% | 9.9% / 20.4% | 120.7% | 3.5 | 10.0 | 167.9 (23) | 9.5 |

"Expands" is the mean number of cities expanded per search. Source: `summary.csv`.

In the Albanian charts and tables, rush hour is called *trafik i rënduar* (D-047).

## Findings

1. **GBFS is cheap but not optimal.** It misses the best route on 33–49% of pairs. 66–79% of the misses cost at most 25% extra, but the worst route costs more than twice the best one (not in normal traffic: 85%). _`summary.csv`, `non_optimal.png`, `extra_cost.png`_
2. **Why it fails: it only looks at h.** Prishtinë → Klinë is 152.4 km with GBFS and 69.6 km with A\*. GBFS goes to Suharekë first (h = 35.4 km), because it looks closer than Fushë Kosovë (h = 42.2 km). The other way round, GBFS finds the best route. _`case_steps.csv`, `map_gbfs_worst.png`_
3. **GBFS depends on the direction.** On 178 of 435 pairs, A → B and B → A cost different amounts. With A\* and RBFS this never happens. _`directions.csv`_
4. **GBFS ignores traffic.** Its route and its work are identical in all 4 configurations, because h in time mode is h in distance mode times a constant. A\* changes its cities on 108 pairs (12.4%) from normal traffic to rush hour. _`traffic.csv`_
5. **Reacting to traffic pays off.** On Klinë → Prizren in rush hour, A\* needs 86.6 min and GBFS 109.6 min. A\*'s own route from normal traffic would take 106.5 min. _`cases.csv`, `map_rush_hour.png`_
6. **A\* and RBFS are always optimal**, and take the same roads on every pair. Their costs also match an independent Dijkstra. _`experiments.csv`_
7. **RBFS pays with repeated work.** In rush hour it expands 168 cities on average, against 10 for A\*. The median is only 23: a few hard pairs cause most of it. Worst: Kamenicë → Deçan without traffic, 11,136 against 27. The cost grows with the length of the route. _`summary.csv`, `hops.csv`, `map_rbfs_repeats.png`_
8. **RBFS saves some memory, mainly on long routes.** Rush hour: 14.8 cities against 17.3 for A\* on average, and 23.3 against 27.7 on routes of 6 or more roads. _`summary.csv`, `memory_by_hops.png`_
9. **Fewest roads is not shortest.** BFS misses the best route on 40–61% of pairs. Mitrovicë → Shtime: 4 roads and 135.0 km, against 5 roads and 79.7 km. _`cases.csv`, `map_bfs_longer.png`_
10. **When GBFS is a good choice.** On Vushtrri → Dragash in rush hour it finds the best route with 5 expansions, A\* needs 29. GBFS fits when a fast, decent answer is enough. _`cases.csv`, `map_gbfs_best.png`_
11. **RBFS can't prove that there is no route.** For a cut-off city, the others stop after 29 expansions; RBFS hits its limit of 200,000. _`cutoff.csv`_
12. **For GBFS, A\* and RBFS, runtime grows with the expansions.** Median against GBFS: A\* 1.8 to 2.4 times, RBFS 4.4 to 9.3 times. BFS is the exception: 2.7 times the expansions of GBFS, but only 1.1 times its median time. _`runtime.csv`, `runtime.png`_

## Limits (say these in the report)

- **Small graph.** 30 cities, at most 7 roads apart. Every search in the comparison takes well under 0.1 s, so the speed differences don't matter to a user here.
- **RBFS's memory advantage is small here.** By distance it needs less than A\* on 351 pairs, but more on 222. Its advantage in theory (linear memory) shows on large graphs.
- **Memory is counted in cities held, not in bytes**, and differently for RBFS (its recursion stack) than for the others.
- **The heuristic is weak in time mode.** It assumes 110 km/h in a straight line. That keeps it admissible, but A\* and RBFS expand more than by distance.
- **Traffic is a simple model:** three levels, one step up near big cities in rush hour. It is not measured traffic.
- **Extra cost has two averages.** Always say which one: over all pairs, or only over the worse routes.
- **Runtimes are from one laptop** (i5-8250U, plugged in). Medians moved by up to about 13% between runs, so prefer ratios and expansions to milliseconds.

## How it was checked (2026-12-23)

- A separate script without pandas and without the project's code recomputed the results from `roads.json` and `experiments.csv`: every route, its cost, the optimal cost (own Dijkstra), and all summary numbers. 94,444 checks, 0 differences.
- The numbers match those measured while planning (`PHASE6_EXPERIMENTS.md` §2).
- The command gives the same results without a network connection. Between runs, only the runtimes change.
- **Still open:** the author's check of the rest of the Albanian wording, the charts and the cases.
