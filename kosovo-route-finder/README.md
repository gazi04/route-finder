# Kosovo Route Finder: app guide

A Streamlit app that finds routes between 30 cities in Kosovo on 57 main roads. It replays each search step by step and compares four hand-written algorithms, so you can see why a fast search can still pick a bad route.

![One step of a GBFS search from Prishtinë to Klinë](screenshots/replay.png)

## The algorithms

| Algorithm | Chooses the next city by | Best route? | Main point |
| - | - | - | - |
| **GBFS** (main) | straight-line estimate to the goal, h | Not always | Does the least work, but ignores the road already travelled and the traffic |
| **A\*** | cost so far + estimate, g + h | Always | The reference for the best route |
| **RBFS** | g + h, keeping little in memory | Always | As good as A\*, but expands many cities again and again |
| **BFS** | number of roads | Only the fewest roads | The baseline without an estimate |

"Best" means shortest or fastest, depending on what you optimise. A\* and RBFS can promise it because the estimate is never higher than the real cost.

## Install and run

Installing needs the internet. After that, the app works offline. Run every command from this folder:

```bash
cd kosovo-route-finder
```

**With [uv](https://docs.astral.sh/uv/)** (recommended; it also gets Python 3.13 if needed):

```bash
uv sync
uv run streamlit run app.py
```

**With pip** and Python 3.13:

```bash
python3.13 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at <http://localhost:8501>.

## Using the app

1. Pick a **start** and a **destination**.
2. Pick an **algorithm**, or **All** to compare the four.
3. Optimise by **distance** or **travel time**. For time, also pick the traffic: none, normal or rush hour.
4. Optionally **close roads**, then press **Search**.

Below the map, move through the search with the buttons or the slider. Grey cities are explored, yellow rings are waiting in the frontier, and orange is the current city. Hover over a city for its values. **All** also shows a comparison table, charts and a short explanation:

![Comparison table, charts and explanation](screenshots/compare_table.png)

## Main results

From all 870 city pairs in 4 configurations (distance, and time with three traffic levels):

- GBFS misses the best route on **33–49%** of the pairs. Its worst route costs more than twice the best one.
- GBFS expands **3.5** cities on average, A\* **6.4 to 10.0**.
- A\* and RBFS always find the best route, but RBFS expands **34 to 168** cities on average.
- GBFS takes the same route in any traffic; A\* changes its route when that saves time.

All findings, with sources and limits: [docs/RESULTS.md](../docs/RESULTS.md).

## Tests and experiments

These need the uv install.

```bash
uv run pytest                                         # all tests, about a minute
uv run pytest -m story                                # checks that the data still supports the findings
uv run python -m kosovo_route_finder.experiments      # all searches; overwrites results/
```

The experiments write CSV files to `results/`, and the charts, maps and tables for the report (in Albanian) to `results/report/`.

## Data

| File in `data/` | Content | Source |
| - | - | - |
| `cities.json` | 30 cities with coordinates | Project specification |
| `road_pairs.json` | The 47 pairs of neighbouring cities, with their usual traffic | Project specification |
| `roads.json`, `road_geometry.json` | 57 roads with length, type and shape | OSRM, from OpenStreetMap |
| `kosovo_border.geojson` | Country outline | geoBoundaries |

**Check it:** compare city coordinates with [OpenStreetMap](https://www.openstreetmap.org), and road lengths with the Google Maps links in [`data/roads_review.md`](data/roads_review.md).

**Change it:**

1. Don't edit `roads.json`; it is generated. Create `data/road_overrides.json` with your corrections, for example:
   ```json
   { "lipjan-ferizaj-2": { "base_traffic": "high" } }
   ```
2. Rebuild offline from the saved OSRM answers: `uv run python tools/fetch_roads.py`. Only new city pairs need `--fetch`, which goes online.
3. Run the tests, the story checks and the experiments again.

More detail: [docs/DATA.md](../docs/DATA.md).

## Project layout

```
app.py                     the Streamlit page (no search logic)
src/kosovo_route_finder/   graph, costs, heuristics, search, map, comparison, experiments
  algorithms/              BFS, GBFS, A* and RBFS, written by hand
data/                      cities, roads, border
tests/                     pytest suite
tools/fetch_roads.py       builds the road data
results/                   output of the experiments
```

## Limits

- The graph is small, so every algorithm feels instant here. Compare the cities expanded, not the milliseconds.
- Traffic is a simple model with three levels, not measured data.
- If closed roads leave no route, RBFS can't prove it and stops at a limit of 200,000 expansions.

## Deploy (optional, not tested yet)

On [Streamlit Community Cloud](https://streamlit.io/cloud), connect the GitHub repository, choose `kosovo-route-finder/app.py` and Python 3.13. It installs from `uv.lock`. If the page doesn't load, remove `address = "localhost"` from `.streamlit/config.toml`.

## Credits

- Roads: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) (ODbL), routed with [OSRM](https://project-osrm.org)
- Border: [geoBoundaries](https://www.geoboundaries.org) / © OpenStreetMap contributors (CC BY-SA 2.0)
- Algorithms: S. Russell and P. Norvig, *Artificial Intelligence: A Modern Approach*, 3rd ed., chapter 3
