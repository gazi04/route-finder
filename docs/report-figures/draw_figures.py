"""Draw the three report figures that the experiments don't make (chapters 2, 3 and 4).

Run from ``kosovo-route-finder/``: ``uv run python ../docs/report-figures/draw_figures.py``.
It writes the PNG files next to this script. All numbers come from the project's own data.
"""

# ruff: noqa: E501
import math
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from kosovo_route_finder.enums import CostMode, RoadType, Scenario
from kosovo_route_finder.graph import load_network, make_view
from kosovo_route_finder.heuristics import make_heuristic
from kosovo_route_finder.mapdata import load_border, load_road_geometry
from kosovo_route_finder.report_labels import number

OUT = Path(__file__).parent
WIDTH = 6.3  # inches: the text width of the report
FONT = {"family": "DejaVu Sans"}
network = load_network()


def save(fig: Figure, name: str) -> None:
    fig.savefig(OUT / name, dpi=300, facecolor="white", bbox_inches="tight", pad_inches=0.05)


def example_graph() -> None:
    """The part of the graph around Malishevë and Prizren, used as the example in chapter 2."""
    view = make_view(network, CostMode.DISTANCE, Scenario.NORMAL)
    h = make_heuristic(network.cities, "prizren", CostMode.DISTANCE)
    at = {
        "malisheve": (0, 1.0), "suhareke": (3.1, 1.75), "rahovec": (3.1, 0.25), "drenas": (0, 2.5),
        "prizren": (6.2, 1.0), "shtime": (4.6, 2.75), "prishtine": (2.1, 2.75), "gjakove": (4.6, -0.75),
    }  # fmt: skip
    fig = Figure(figsize=(WIDTH, 3.5))
    ax = fig.add_axes((0, 0, 1, 1))
    best = {("malisheve", "rahovec"), ("rahovec", "prizren")}
    greedy = {("malisheve", "suhareke"), ("suhareke", "prizren")}
    ids = list(at)
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            if not view.has_edge(a, b):
                continue
            keys = {(a, b), (b, a)}
            color, width, style = "#9e9e9e", 1.2, "-"
            if keys & best:
                color, width, style = "#1f77b4", 2.6, "--"
            elif keys & greedy:
                color, width, style = "#d62728", 2.6, "-"
            (x1, y1), (x2, y2) = at[a], at[b]
            ax.plot([x1, x2], [y1, y2], color=color, lw=width, ls=style, zorder=1)
            ax.text((x1 + x2) / 2, (y1 + y2) / 2, number(view.km(a, b), 1), ha="center", va="center",
                    fontsize=8.5, bbox={"fc": "white", "ec": "none", "pad": 1.5}, zorder=2, **FONT)  # fmt: skip
    for cid, (x, y) in at.items():
        ends = {"malisheve": "Nisja: ", "prizren": "Destinacioni: "}
        text = f"{ends.get(cid, '')}{network.cities[cid].name}\nh = {number(h(cid), 1)}"
        ax.text(x, y, text, ha="center", va="center", fontsize=8.5, zorder=3,
                bbox={"boxstyle": "round,pad=0.4", "fc": "#fff3cd" if cid in ends else "#f5f5f5",
                      "ec": "#424242", "lw": 0.9}, **FONT)  # fmt: skip
    ax.legend(
        [Line2D([], [], color="#1f77b4", lw=2.6, ls="--"), Line2D([], [], color="#d62728", lw=2.6)],
        ["Shtegu optimal: 43,5 km", "Shtegu i GBFS: 48,3 km"],
        loc="lower left", fontsize=8.5, frameon=False, handlelength=3,
    )  # fmt: skip
    ax.set_xlim(-0.95, 7.3)
    ax.set_ylim(-1.15, 3.15)
    ax.axis("off")
    save(fig, "example_graph.png")


def network_map() -> None:
    """All 30 cities and 57 roads, coloured by road type."""
    fig = Figure(figsize=(WIDTH, 6.1))
    ax = fig.add_axes((0, 0, 1, 1))
    for ring in load_border():
        ax.plot([p[0] for p in ring], [p[1] for p in ring], color="#bdbdbd", lw=0.8, zorder=1)
    style = {
        RoadType.REGIONAL: ("#8c8c8c", 1.3, "Regjionale"),
        RoadType.MAIN: ("#1f77b4", 1.6, "Kryesore"),
        RoadType.HIGHWAY: ("#e07b00", 2.4, "Autostradë"),
    }
    shapes = load_road_geometry()
    for order, (kind, (color, width, _)) in enumerate(style.items()):
        for road in network.roads.values():
            if road.type is kind:
                points = shapes[road.id]
                ax.plot([p[0] for p in points], [p[1] for p in points], color=color, lw=width,
                        zorder=2 + order)  # fmt: skip
    left = {"obiliq", "mitrovice", "peje", "decan", "gjakove", "suhareke",
            "shtime", "prizren", "drenas", "malisheve", "rahovec", "vushtrri"}  # fmt: skip
    above = {"istog", "skenderaj", "podujeve", "kline", "zubin_potok"}
    below = {"fushe_kosove"}
    for cid, city in network.cities.items():
        ax.plot(city.lon, city.lat, "o", color="black", ms=4.5, mec="white", mew=0.7, zorder=6)
        dx, ha = (
            (0.0, "center")
            if cid in above | below
            else ((-0.018, "right") if cid in left else (0.018, "left"))
        )
        dy, va = (0.017, "bottom") if cid in above else (0.0, "center")
        if cid in below:
            dy, va = -0.016, "top"
        ax.text(city.lon + dx, city.lat + dy, city.name, ha=ha, va=va, fontsize=7.5, zorder=7,
                bbox={"fc": "white", "ec": "none", "alpha": 0.75, "pad": 0.6}, **FONT)  # fmt: skip
    ax.set_aspect(1 / math.cos(math.radians(42.6)))
    ax.legend(
        [Line2D([], [], color=c, lw=w) for c, w, _ in reversed(style.values())],
        [name for _, _, name in reversed(style.values())],
        title="Lloji i rrugës", loc="upper left", fontsize=8.5, title_fontsize=8.5, frameon=False,
    )  # fmt: skip
    ax.axis("off")
    save(fig, "network_map.png")


def architecture() -> None:
    """From the data files to the application and the experiments."""
    fig = Figure(figsize=(WIDTH, 4.35))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 70)
    ax.axis("off")

    def box(x: float, y: float, w: float, h: float, title: str, text: str, color: str) -> None:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=color,
                                    ec="#424242", lw=0.9))  # fmt: skip
        ax.text(
            x + w / 2,
            y + h - 2.6,
            title,
            ha="center",
            va="top",
            fontsize=8.6,
            weight="bold",
            **FONT,
        )
        ax.text(
            x + w / 2,
            y + h - 6.6,
            text,
            ha="center",
            va="top",
            fontsize=7.4,
            linespacing=1.35,
            **FONT,
        )

    def arrow(a: tuple[float, float], b: tuple[float, float], style: str = "-") -> None:
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=11, lw=1.1, ls=style,
                                     color="#424242", shrinkA=0, shrinkB=0))  # fmt: skip

    data, core, use = "#e3f2fd", "#fff3cd", "#e8f5e9"
    box(
        2,
        52,
        28,
        16,
        "Mbledhja e të dhënave",
        "OSRM (një herë, online)\ntools/fetch_roads.py",
        data,
    )
    box(36, 52, 28, 16, "Të dhënat", "cities.json\nroads.json", data)
    box(70, 52, 28, 16, "Rrjeti rrugor", "graph.py: kontrollimi\ni të dhënave", core)
    box(2, 27, 28, 17, "Heuristika", "heuristics.py: h(n)\nsipas destinacionit", core)
    box(36, 27, 28, 17, "Kërkimi", "search.py dhe\nalgorithms/: GBFS, A*,\nRBFS, BFS", core)
    box(70, 27, 28, 17, "Pamja e grafit", "make_view: kriteri, trafiku,\nrrugët e mbyllura", core)
    box(8, 2, 38, 16, "Aplikacioni", "app.py: harta, hapat,\nkrahasimi i algoritmeve", use)
    box(54, 2, 38, 16, "Eksperimentet", "experiments.py: tabelat,\ngrafikët, hartat", use)
    arrow((30, 60), (36, 60))
    arrow((64, 60), (70, 60))
    arrow((84, 52), (84, 44))
    arrow((70, 35.5), (64, 35.5))
    arrow((30, 35.5), (36, 35.5))
    arrow((44, 27), (32, 18))
    arrow((56, 27), (68, 18))
    save(fig, "architecture.png")


if __name__ == "__main__":
    example_graph()
    network_map()
    architecture()
