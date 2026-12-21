# Data: cities and roads

_Last updated: 2026-12-21. Decisions: D-020 to D-024 in `DECISIONS.md`._

## Model

- **Nodes:** cities (about 30). There are no inner-city nodes.
- **Edges:** **main inter-city roads only**, meaning motorways, national (M) roads and main regional roads, each linking two **neighbouring** cities directly.
  - Inner-city streets, local and village roads, and off-road tracks are never included. They aren't edges, so the graph stays small (about 30 nodes, about 50–100 edges) and the algorithms stay fast.
- A city pair can have **up to 3 parallel roads**, for example Ferizaj–Kaçanik on the R6 highway versus the old M2 road.

## Cities (D-020)

The 30 cities, names and coordinates come from spec §4.1, as approved by the author.

The coordinates are approximate city centres. They are used for:
- the heuristic (haversine distance)
- drawing the map
- the start and end points of each OSRM query

## Roads: pipeline (D-021, D-022)

```
data/road_pairs.json  --(tools/fetch_roads.py, one-time, online)-->  data/roads.json
   (hand-picked pairs)          OSRM queries + filters              (+ data/road_geometry.json,
                                                                       data/roads_review.md)
```

1. **Input `data/road_pairs.json`:** hand-picked pairs of neighbouring cities, each with a `base_traffic`. The spec's 47 pairs are the starting list (O-07: pairs still to be reviewed).
2. **Query:** one request per **unordered** pair (A→B, never B→A as well) to OSRM, a free routing engine on OpenStreetMap data, with `alternatives=3`, `steps=true` and `overview=simplified`.
   - The OSRM server computes the routes using its own precomputed road graph (Contraction Hierarchies). We don't brute-force anything.
   - Each response gives the distance, the duration, the shape of the route and the road refs (R6, M2, …).
3. **Filters**, so there are no duplicates:
   - **Through another city:** if a route passes within `VIA_CITY_RADIUS_KM` (2 km) of a city other than its endpoints, drop it. It duplicates existing edges, for example Prishtinë→Ferizaj via Lipjan equals Prishtinë–Lipjan plus Lipjan–Ferizaj. If even the **fastest** route does this, flag the pair as not directly connected, for the author to decide.
   - **Almost the same road:** keep an alternative only if it shares at most 70% of its route with an already-kept road for that pair, **or** its km differs by more than 5%.
   - **At most 3** roads per pair, ordered fastest first.
4. **Road type:** taken from the dominant road ref by distance. `R…` → `highway`; `M…` → `main`; anything else → `regional`. The author can override it.
5. **Output:**
   - `data/roads.json`: the roads used by the app (schema below).
   - `data/road_geometry.json`: the simplified shape of each road id, for drawing real road shapes on the map later (optional for the UI).
   - `data/roads_review.md`: a human-readable list of what was kept, dropped and flagged, and why.
6. **Cache:** raw OSRM responses are saved in `data/raw/osrm/`. A rerun uses the cache, so results are reproducible and the server isn't hit again.
7. **Author check:** spot-check a few km values in Google Maps, and set `base_traffic` for the alternatives. The loader still enforces `km >= haversine` on every road.

### `roads.json` schema

```json
{
  "id": "ferizaj-kacanik-1",
  "from": "ferizaj",
  "to": "kacanik",
  "km": 17.8,
  "type": "highway",
  "base_traffic": "medium",
  "ref": "R6",
  "source": "osrm"
}
```

- Ids are `<from>-<to>-<n>`, with `n = 1..3` (1 = fastest).
- `source` is `osrm`, `manual` or `placeholder`. Placeholder km = `ceil(haversine × 1.25 × 10) / 10`, which is used until the tool has run.
- OSRM's own duration is **not** used for costs. Travel time comes from our speed and traffic model (spec §5). The OSRM minutes can be kept in `roads_review.md` for reference.

### Tool rules (`tools/fetch_roads.py`)

- Uses stdlib `urllib` only, and lives in `kosovo-route-finder/tools/`, outside the package. The app never imports it and never goes online.
- Uses the public OSRM demo server: at most **1 request per second**, a generic `User-Agent`, and only city coordinates are sent (no personal data). The volume is about 50 requests, sent once.
- The thresholds (`MAX_ALTERNATIVES=3`, `OVERLAP_MAX=0.70`, `KM_DIFF_MIN=0.05`, `VIA_CITY_RADIUS_KM=2.0`) are constants at the top of the tool.

## Parallel roads in the search (D-023)

- `make_view` **collapses the parallel roads for each pair to the cheapest one** under the current cost mode and traffic scenario, after closures. Ties break by road id.
- The algorithms still see a simple graph (one edge per city pair), so there are no algorithm changes and no slowdown.
- `SearchResult.path_roads` lists the road ids used, so the map can draw the right road.
- Closures are **per road id**. Closing the highway leaves the old road open.
- The heuristic stays admissible, because every road has `km >= haversine`.
- **Modelling note for the report:** between two neighbouring cities, every driver takes the best road. The algorithms decide *which cities* the route passes through. GBFS therefore also gets the best road per hop, while its *city sequence* still ignores costs.

### Traffic story with parallel roads

Rush hour bumps **every** road touching a big city, so parallel roads with the same `base_traffic` keep the same ranking. For the "rush hour changes A\*'s route" case, alternatives need **deliberate, different** `base_traffic` values. For example:

- Highway: medium in Normal, high in rush hour, factor 2.0. Time per km ∝ 2.0 / 110 ≈ 0.0182.
- Old road: low in Normal, medium in rush hour, factor 1.4. Time per km ∝ 1.4 / 80 = 0.0175.

So in rush hour the old road wins when the km are similar. The author sets these values, and `test_story` checks that at least one such case exists.
