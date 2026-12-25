# Kosovo Route Finder

An app that finds routes between 30 cities in Kosovo and shows, step by step, how each search algorithm gets there. **Greedy Best-First Search (GBFS)** is the main algorithm; it is compared with **A\***, **RBFS** and **BFS**. University project for Fundamentals of Artificial Intelligence (UKZ Gjilan).

![Routes of the four algorithms from Prishtinë to Klinë](kosovo-route-finder/screenshots/compare_map.png)

With [uv](https://docs.astral.sh/uv/) installed:

```bash
cd kosovo-route-finder
uv sync
uv run streamlit run app.py
```

- [**App guide**](kosovo-route-finder/README.md): install (also with pip), use, tests, experiments, data, credits
- [**Results**](docs/RESULTS.md): what 13,920 searches show about the four algorithms
- [**Project notes**](docs/README.md): specification, plans and decisions
