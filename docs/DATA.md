# Data: cities and roads

_Last updated: 2026-12-22. Decisions: D-020 to D-024 and D-035 in `DECISIONS.md`._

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
2. **Query:** one request per **unordered** pair (A→B, never B→A as well) to OSRM, a free routing engine on OpenStreetMap data, with `alternatives=3`, `steps=true`, `overview=full` and `geometries=geojson`. Full geometry is needed for exact filters; the tool simplifies it itself (Douglas–Peucker, 30 m) for `road_geometry.json` (D-035).
   - The OSRM server computes the routes using its own precomputed road graph (Contraction Hierarchies). We don't brute-force anything.
   - Each response gives the distance, the duration, the shape of the route and the road refs (R6, M2, …).
3. **Filters**, so there are no duplicates:
   - **Through another city:** if a route passes within `VIA_CITY_RADIUS_KM` (2 km) of a city other than its endpoints (point-to-segment distance, not just vertices) **on an ordinary road**, drop it. Parts on a motorway (R6/R7) don't count: a motorway skirting a town is a separate road (D-037). It duplicates existing edges, for example Prishtinë→Ferizaj via Lipjan equals Prishtinë–Lipjan plus Lipjan–Ferizaj. If **every** route does this, the fastest is kept anyway as `-1` and flagged as not directly connected (O-07), so every pair keeps a road.
   - **Almost the same road:** keep an alternative only if it shares at most 70% of its length with **each** already-kept road for that pair. Shared length = segments with identical endpoints (OSRM routes in one response share node coordinates). The km difference is shown in the review but no longer decides anything (author, 2026-12-22, D-035).
   - **At most 3** roads per pair, ordered fastest first.
4. **Road type** (D-035): refs are normalised (`"M-2; E 80"` → `M2`; E refs ignored), and the dominant ref is the one with the most distance.
   - `highway` if ≥ 50% of the distance is on OSRM motorway-class steps (the demo server sends no classes, so in practice this never fires; D-036), or the dominant ref is `R6` or `R7` (Kosovo's motorways; other `R…` refs such as R101 are regional roads)
   - `main` if the dominant ref is `M…` or `N…`
   - `regional` otherwise
   - no refs at all → the spec hint from `road_pairs.json`, flagged. A type that differs from the hint is flagged too.
5. **Output:**
   - `data/roads.json`: the roads used by the app (schema below).
   - `data/road_geometry.json`: the simplified shape of each road id, for drawing real road shapes on the map later (optional for the UI).
   - `data/roads_review.md`: a human-readable list of what was kept, dropped and flagged, and why.
6. **Cache:** raw OSRM responses are saved in `data/raw/osrm/`. A rerun uses the cache, so results are reproducible and the server isn't hit again.
7. **km:** rounded to 0.1. If OSRM's km is below the straight line (possible on short pairs after snapping), it is raised to `ceil(haversine × 10) / 10` and flagged, because the loader rejects `km < haversine`.
8. **No route** (OSRM `NoRoute`): the pair keeps its placeholder road, flagged.
9. **Author overrides:** the optional `data/road_overrides.json` is applied last, so a rerun keeps the author's edits:
   ```json
   { "ferizaj-kacanik-2": { "base_traffic": "high" }, "prishtine-obiliq-1": { "km": 9.4, "type": "main" }, "gjilan-viti-3": { "drop": true } }
   ```
   Fields: `base_traffic`, `type`, `km` (sets `source: manual`), `drop`. Unknown ids, fields or values are errors, and a pair's last road can't be dropped.
10. **Author check:** spot-check a few km values with the review's Google Maps links, and set `base_traffic` for the alternatives in `road_overrides.json` (D-024).
11. **Safety net:** before writing, the tool runs the app's own loader (`build_network`) on the result, then writes each file atomically.

### `road_pairs.json` schema (tool input)

```json
{ "id": "ferizaj-kacanik", "from": "ferizaj", "to": "kacanik", "type": "highway", "base_traffic": "medium" }
```

`type` is the spec's hint. The tool's ref-based type wins when it has one.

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

- Uses stdlib `urllib` only (plus the package's own helpers), and lives in `kosovo-route-finder/tools/`, outside the package. The app never imports it and never goes online.
- **Offline by default:** `uv run python tools/fetch_roads.py` builds from the cache only; when pairs are missing it lists them, exits 1 and writes nothing. `--fetch` fetches only the missing pairs (a rerun costs 0 requests). To refetch a pair, delete its cache file.
- Retries 429, 5xx and connection errors after 2, 4 and 8 s, then stops; pairs fetched so far stay cached. OSRM's own errors (`NoRoute`) are not retried.
- Uses the public OSRM demo server: at most **1 request per second**, a generic `User-Agent`, and only city coordinates are sent (no personal data). The volume is about 50 requests, sent once.
- The thresholds (`MAX_ALTERNATIVES=3`, `OVERLAP_MAX=0.70`, `VIA_CITY_RADIUS_KM=2.0`, `MOTORWAY_SHARE_MIN=0.5`, `HIGHWAY_REFS={R6, R7}`) are constants at the top of the tool.

## Border outline (`kosovo_border.geojson`, D-039)

- **Source:** geoBoundaries, `gbOpen/XKX/ADM0`, the simplified file (boundary ID `XKX-ADM0-92638718`, boundary year 2021, build date Nov 02, 2026). The data comes from OpenStreetMap.
  - API: `https://www.geoboundaries.org/api/current/gbOpen/XKX/ADM0/`. The file is the URL in its `simplifiedGeometryGeoJSON` field.
- **Downloaded:** 2026-12-22, once, with a generic User-Agent. Saved unchanged: 28,042 bytes, sha256 starts `509d9ae45db6cbd9`.
- **Licence:** Creative Commons Attribution-ShareAlike 2.0 (OpenStreetMap data, `https://www.openstreetmap.org/copyright`). Attribution in the app: "Border: geoBoundaries / © OpenStreetMap contributors".
- **Content:** 1 feature, one `Polygon` with no holes, 994 points. lon 20.014–21.790, lat 41.858–43.273. All 30 cities lie inside it (checked at download).
- **Use:** only the outer ring, drawn as one thin grey line. The app reads only this local file and still draws the map without it.
- **To get it again:** call the API above and download its `simplifiedGeometryGeoJSON` URL.

## Parallel roads in the search (D-023)

- `make_view` **collapses the parallel roads for each pair to the cheapest one** under the current cost mode and traffic scenario, after closures. Ties break by road id.
- The algorithms still see a simple graph (one edge per city pair), so there are no algorithm changes and no slowdown.
- `SearchResult.path_roads` lists the road ids used, so the map can draw the right road.
- Closures are **per road id**. Closing the highway leaves the old road open.
- The heuristic stays admissible, because every road has `km >= haversine`.
- **Modelling note for the report:** between two neighbouring cities, every driver takes the best road. The algorithms decide *which cities* the route passes through. GBFS therefore also gets the best road per hop, while its *city sequence* still ignores costs.

### Traffic story with parallel roads (corrected 2026-12-21)

Rush hour raises **every** road touching a big city by one level, so both parallel roads of a pair get bumped:

| Base level | Normal factor | Rush-hour factor | Rush-hour multiplier |
|---|---|---|---|
| low | 1.0 | 1.4 | ×1.40 |
| medium | 1.4 | 2.0 | ×1.43 |
| high | 2.0 | 2.0 | **×1.00** |

- **low and medium bump almost equally** (×1.40 vs ×1.43). Two parallel roads with those levels almost never swap rank in rush hour. An earlier version of this doc claimed a medium highway vs a low old road would switch. That was wrong: the old road already wins in Normal (1.4/110 ≈ 0.0127 vs 1.0/80 = 0.0125 min-factor per km).
- **A switch needs one road already at `high`.** A `high` road doesn't get worse in rush hour, while the other one does. For example (`tests/toy.py`): a 24 km low highway vs a 10 km high old road.
  - Normal: highway 13.1 min, old road 15.0 min, so the **highway** wins.
  - Rush hour: highway 18.3 min, old road 15.0 min, so the **old road** wins.
- **The main rush-hour mechanism is between different city pairs**, not parallel roads. Roads touching big cities get slower and roads elsewhere don't, so A\* may route around a big city. That's the spec §5.2 story, and it needs no special data.
- When the author sets `base_traffic` for alternatives (D-024), these rules decide whether a road switch can happen. `test_story` checks that at least one rush-hour route change exists.
