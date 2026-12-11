"""Draw the report and slide figures (diagrams + charts) into deliverables/figures/.

Diagrams are drawn from coordinates below, so they stay in step with the code
and can be regenerated. Charts read the CSVs written by benchmarks/.
Development tool only (matplotlib is not part of the application).
"""

from __future__ import annotations

import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results"
OUT = ROOT / "deliverables" / "figures"

INK = "#1d232a"
MUTED = "#5b6672"
LINE = "#8a96a3"
FILL = {"start": "#e8f1fb", "process": "#ffffff", "decision": "#fff4e5", "io": "#eefaf6",
        "layer": "#f4f6f8"}
EDGE = {"start": "#257de0", "process": "#5b6672", "decision": "#d98a00", "io": "#00a37f",
        "layer": "#c3ccd5"}
# Categorical slots 1-3 (light mode) of the validated palette; labels are always direct.
SERIES = ["#257de0", "#f47230", "#00b894", "#6a4ce2", "#ec4647", "#008a17"]
plt.rcParams.update({
    "font.family": "Segoe UI",
    "font.size": 10,
    "axes.edgecolor": "#c3ccd5",
    "axes.labelcolor": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": "#e6eaee",
    "grid.linewidth": 0.8,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
})


# ------------------------------------------------------------------ diagram helpers
class Diagram:
    def __init__(self, width: float, height: float, title: str = "") -> None:
        self.fig, self.ax = plt.subplots(figsize=(width, height))
        self.ax.set_xlim(0, width)
        self.ax.set_ylim(0, height)
        self.ax.axis("off")
        self.ax.grid(False)
        self.nodes: dict[str, tuple[float, float, float, float]] = {}
        if title:
            self.ax.text(0.15, height - 0.25, title, fontsize=12, fontweight="bold", color=INK,
                         va="top")

    def box(self, key: str, x: float, y: float, text: str, kind: str = "process",
            w: float = 2.6, h: float = 0.62) -> None:
        self.nodes[key] = (x, y, w, h)
        if kind == "decision":
            pts = [(x, y + h / 2 + 0.12), (x + w / 2, y), (x, y - h / 2 - 0.12), (x - w / 2, y)]
            self.ax.add_patch(Polygon(pts, closed=True, facecolor=FILL[kind],
                                      edgecolor=EDGE[kind], linewidth=1.4))
        else:
            style = "round,pad=0.02,rounding_size=0.28" if kind == "start" else \
                "round,pad=0.02,rounding_size=0.06"
            self.ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=style,
                                             facecolor=FILL[kind], edgecolor=EDGE[kind],
                                             linewidth=1.4))
        self.ax.text(x, y, text, ha="center", va="center", fontsize=9, color=INK, wrap=True)

    def _anchor(self, key: str, side: str) -> tuple[float, float]:
        x, y, w, h = self.nodes[key]
        extra = 0.12 if side in ("top", "bottom") else 0
        return {
            "top": (x, y + h / 2 + extra * 0),
            "bottom": (x, y - h / 2),
            "left": (x - w / 2, y),
            "right": (x + w / 2, y),
        }[side]

    def arrow(self, a: str, b: str, label: str = "", sa: str = "bottom", sb: str = "top",
              rad: float = 0.0, via: list[tuple[float, float]] | None = None) -> None:
        start, end = self._anchor(a, sa), self._anchor(b, sb)
        points = [start, *(via or []), end]
        for p, q in zip(points[:-2], points[1:-1], strict=False):
            self.ax.plot([p[0], q[0]], [p[1], q[1]], color=LINE, linewidth=1.3)
        last_from = points[-2]
        self.ax.add_patch(FancyArrowPatch(last_from, end, arrowstyle="-|>", mutation_scale=12,
                                          color=LINE, linewidth=1.3,
                                          connectionstyle=f"arc3,rad={rad}"))
        if label:
            lx = (points[0][0] + points[1][0]) / 2
            ly = (points[0][1] + points[1][1]) / 2
            self.ax.text(lx + 0.08, ly + 0.05, label, fontsize=8, color=MUTED,
                         bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})

    def save(self, name: str) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(OUT / name)
        plt.close(self.fig)


# ------------------------------------------------------------------ diagrams
def flow_dispatch() -> None:
    d = Diagram(7.2, 9.6, "Figure: one dispatch round (all strategies)")
    d.box("event", 3.6, 8.7, "Event popped from the event queue\n(incident, arrival, closure ...)",
          "start", w=4.2)
    d.box("handle", 3.6, 7.7, "Update state: units, requests, roads", w=3.6)
    d.box("need", 3.6, 6.65, "Dispatch\nneeded?", "decision", w=2.0)
    d.box("rank", 3.6, 5.55, "Re-rank waiting requests\n(severity, aging, report time)", w=3.6)
    d.box("reach", 3.6, 4.5, "Mark requests no unit can reach\n(reverse BFS on open roads)",
          w=3.6)
    d.box("alloc", 3.6, 3.45, "strategy.allocate(pending, units)\nV1-V6 (Strategy pattern)",
          "io", w=3.6)
    d.box("send", 3.6, 2.4, "Send each assigned unit: route, ETA,\nschedule UNIT_ARRIVED", w=3.6)
    d.box("explain", 3.6, 1.35, "Record decision + plain-English reason\n(explanation panel)",
          w=3.6)
    d.box("next", 6.3, 6.65, "Next event", "start", w=1.4)
    d.arrow("event", "handle")
    d.arrow("handle", "need")
    d.arrow("need", "rank", "yes")
    d.arrow("need", "next", "no", sa="right", sb="left")
    for a, b in (("rank", "reach"), ("reach", "alloc"), ("alloc", "send"), ("send", "explain")):
        d.arrow(a, b)
    d.arrow("explain", "next", sa="right", sb="bottom", via=[(6.3, 1.35)])
    d.save("flow_dispatch.png")


def flow_astar() -> None:
    d = Diagram(7.2, 9.4, "Figure: A* route search (Dijkstra when h = 0)")
    d.box("init", 3.4, 8.55, "g[start] = 0; push start with f = h(start)", "start", w=4.0)
    d.box("empty", 3.4, 7.5, "Open set\nempty?", "decision", w=2.0)
    d.box("none", 6.2, 7.5, "No route\n(unreachable)", "io", w=1.7)
    d.box("pop", 3.4, 6.4, "Pop junction with the smallest\nf = g + h (binary heap)", w=3.6)
    d.box("goal", 3.4, 5.3, "Is it the\ngoal?", "decision", w=2.0)
    d.box("done", 6.2, 5.3, "Rebuild path from\nparents; cost = g", "io", w=1.9)
    d.box("loop", 3.4, 4.15, "For each open road to a neighbour:\ncandidate = g[current] + time",
          w=3.9)
    d.box("better", 3.4, 3.0, "candidate\n< g[nb]?", "decision", w=2.0)
    d.box("relax", 3.4, 1.85, "g[nb] = candidate; parent[nb] = current\npush / decrease-key "
          "(f = g + h)", w=4.1)
    d.arrow("init", "empty")
    d.arrow("empty", "none", "yes", sa="right", sb="left")
    d.arrow("empty", "pop", "no")
    d.arrow("pop", "goal")
    d.arrow("goal", "done", "yes", sa="right", sb="left")
    d.arrow("goal", "loop", "no")
    d.arrow("loop", "better")
    d.arrow("better", "relax", "yes")
    d.arrow("better", "empty", "no", sa="left", sb="left", via=[(0.6, 3.0), (0.6, 7.5)])
    d.arrow("relax", "empty", sa="left", sb="left", via=[(0.9, 1.85), (0.9, 7.5)])
    d.ax.text(0.2, 0.55, "h(n) = straight-line distance / top road speed: never more than the "
              "true time,\nso the first time the goal is popped its route is optimal.",
              fontsize=8.5, color=MUTED)
    d.save("flow_astar.png")


def flow_hungarian() -> None:
    d = Diagram(7.2, 8.6, "Figure: V5 global assignment (Hungarian algorithm)")
    d.box("batch", 3.6, 7.75, "Take the 40 most urgent waiting requests\nand all available "
          "units", "start", w=4.4)
    d.box("search", 3.6, 6.7, "One backwards Dijkstra per incident junction\n(cached by band "
          "and road version)", w=4.4)
    d.box("cost", 3.6, 5.6, "Cost[i][j] = weight(i) x ETA(unit j -> request i)\nwrong unit "
          "type / unreachable = 1e9", w=4.6)
    d.box("dummy", 3.6, 4.5, "Add 'unserved' columns priced weight x 1 h\n(so some requests "
          "may wait)", w=4.4)
    d.box("solve", 3.6, 3.4, "Hungarian algorithm (potentials, O(n²m))\n-> minimum total "
          "weighted ETA", "io", w=4.4)
    d.box("apply", 3.6, 2.3, "Send matched units; explain choice and\nrunner-up; others keep "
          "waiting", w=4.4)
    for a, b in (("batch", "search"), ("search", "cost"), ("cost", "dummy"), ("dummy", "solve"),
                 ("solve", "apply")):
        d.arrow(a, b)
    d.ax.text(0.3, 1.1, "weight = severity weight (8/4/2/1), halved for support units;\n"
              "aging promotes a waiting request one level every 10 min (capped at High).",
              fontsize=8.5, color=MUTED)
    d.save("flow_hungarian.png")


def architecture() -> None:
    d = Diagram(9.0, 6.6, "Figure: NEXUS layered architecture")
    layers = [
        (5.65, "Presentation (PySide6)", "Command Centre · Algorithm Lab · Replay · Analytics · "
         "map view · Qt signals / QUndoStack commands"),
        (4.55, "Application", "SimulationController (QTimer, commands) · worker threads · "
         "report export"),
        (3.45, "Simulation & dispatch", "SimulationEngine (discrete events) · strategies V1-V6 "
         "· pre-positioning · explanations"),
        (2.35, "Algorithms", "binary heap · binary search · BFS / Dijkstra / A* · Hungarian · "
         "k-means · density grid"),
        (1.25, "Domain & persistence", "RoadNetwork · Incident / Unit / Request · city loaders "
         "(synthetic, Lahore OSM) · SQLite repository"),
    ]
    for y, title, body in layers:
        d.box(title, 4.5, y, "", "layer", w=8.4, h=0.86)
        d.ax.text(0.5, y + 0.17, title, fontsize=10, fontweight="bold", color=INK, va="center")
        d.ax.text(0.5, y - 0.18, body, fontsize=8.5, color=MUTED, va="center")
    for (y1, *_), (y2, *_) in zip(layers, layers[1:], strict=False):
        d.ax.add_patch(FancyArrowPatch((8.4, y1 - 0.43), (8.4, y2 + 0.43), arrowstyle="-|>",
                                       mutation_scale=11, color=LINE))
    d.ax.text(0.5, 0.35, "Arrows: allowed import direction. The core (bottom four layers) never "
              "imports Qt - enforced by tests/unit/test_architecture.py.", fontsize=8.5,
              color=MUTED)
    d.save("architecture.png")


def class_diagram() -> None:
    d = Diagram(10.2, 6.4, "Figure: dispatch strategies (Strategy pattern) and the engine")
    def cls(key, x, y, name, lines, w=2.7):
        h = 0.36 + 0.24 * len(lines)
        d.box(key, x, y, "", "process", w=w, h=h)
        d.ax.text(x, y + h / 2 - 0.2, name, ha="center", fontsize=9.5, fontweight="bold",
                  color=INK)
        d.ax.plot([x - w / 2, x + w / 2], [y + h / 2 - 0.36] * 2, color=EDGE["process"],
                  linewidth=0.8)
        for i, line in enumerate(lines):
            d.ax.text(x - w / 2 + 0.1, y + h / 2 - 0.55 - 0.24 * i, line, fontsize=8, color=INK)
    cls("engine", 1.8, 4.9, "SimulationEngine", ["events: EventQueue", "units, incidents",
                                                 "run_until(t)", "_dispatch()"])
    cls("base", 6.3, 5.0, "«abstract» DispatchStrategy", ["key, label", "make_queue()",
                                                          "queue_priority(request)",
                                                          "allocate(pending, units, ctx)"],
        w=3.3)
    cls("greedy", 4.3, 2.75, "GreedyStrategy", ["eta(request, unit)", "allocate(): one by one"])
    cls("hung", 8.6, 2.75, "HungarianDispatch (V5)", ["aging", "_times_to() cached",
                                                     "allocate(): global"], w=2.6)
    names = [("v1", 1.05, "V1 FifoNearest"), ("v2", 2.95, "V2 PriorityNearest"),
             ("v3", 4.85, "V3 PriorityDijkstra"), ("v4", 6.75, "V4 PriorityAStar")]
    for key, x, text in names:
        d.box(key, x, 0.9, text, "process", w=1.8, h=0.5)
    d.box("v6", 8.95, 0.9, "V6 PrepositionDispatch", "process", w=2.1, h=0.5)
    d.arrow("engine", "base", "uses", sa="right", sb="left")
    d.arrow("greedy", "base", sa="top", sb="bottom")
    d.arrow("hung", "base", sa="top", sb="bottom")
    for key in ("v1", "v2", "v3", "v4"):
        d.arrow(key, "greedy", sa="top", sb="bottom")
    d.arrow("v6", "hung", sa="top", sb="bottom")
    d.save("class_strategies.png")


def sequence_incident() -> None:
    d = Diagram(9.0, 6.4, "Figure: life of an incident (event sequence)")
    lanes = [("Generator", 1.0), ("Event queue", 2.9), ("Engine", 4.8), ("Strategy", 6.6),
             ("Unit", 8.2)]
    for name, x in lanes:
        d.ax.text(x, 5.75, name, ha="center", fontsize=9.5, fontweight="bold", color=INK)
        d.ax.plot([x, x], [5.55, 0.4], color="#c3ccd5", linewidth=1, linestyle="--")
    steps = [
        (1.0, 2.9, 5.2, "schedule INCIDENT_REPORTED (t)"),
        (2.9, 4.8, 4.7, "pop at time t"),
        (4.8, 6.6, 4.2, "allocate(pending, units)"),
        (6.6, 4.8, 3.7, "assignment + reason"),
        (4.8, 8.2, 3.2, "route (A* / next-hop), status EN_ROUTE"),
        (4.8, 2.9, 2.7, "schedule UNIT_ARRIVED (ETA)"),
        (2.9, 4.8, 2.2, "UNIT_ARRIVED -> ON_SCENE, schedule SERVICE_COMPLETE"),
        (2.9, 4.8, 1.55, "SERVICE_COMPLETE -> route home / standby"),
        (2.9, 4.8, 0.9, "UNIT_RETURNED -> AVAILABLE (dispatch again)"),
    ]
    for x1, x2, y, label in steps:
        d.ax.add_patch(FancyArrowPatch((x1, y), (x2, y), arrowstyle="-|>", mutation_scale=11,
                                       color=SERIES[0] if x2 > x1 else MUTED, linewidth=1.3))
        d.ax.text(min(x1, x2) + 0.05, y + 0.08, label, fontsize=8, color=INK)
    d.save("sequence_incident.png")


# ------------------------------------------------------------------ charts
def read(name: str) -> list[dict[str, str]]:
    path = RESULTS / name
    if not path.exists():
        print(f"  (skipped: {name} not found)")
        return []
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def label_end(ax, xs, ys, text, color, dy: float = 0) -> None:
    ax.annotate(text, (xs[-1], ys[-1]), xytext=(6, dy), textcoords="offset points",
                va="center", fontsize=9, color=INK)
    ax.plot(xs[-1], ys[-1], "o", color=color, markersize=6, markeredgecolor="white",
            markeredgewidth=1.5)


def chart_e1() -> None:
    rows = [r for r in read("e1_routing.csv") if r["city"].startswith("grid")]
    if not rows:
        return
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.8))
    panels = (("explored", "Junctions settled (median of 20 routes)", "Search work"),
              ("time_ms", "Time per route in ms (median of 20)", "Time"))
    # BFS and Dijkstra settle almost the same number of junctions: nudge labels apart
    nudge = {"explored": {"BFS": -7, "Dijkstra": 7}, "time_ms": {}}
    for ax, (col, ylabel, title) in zip(axes, panels, strict=True):
        for k, algo in enumerate(["BFS", "Dijkstra", "A*"]):
            pts = sorted((int(r["junctions"]), float(r[col])) for r in rows
                         if r["algorithm"] == algo)
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            ax.plot(xs, ys, color=SERIES[k], linewidth=2, marker="o", markersize=5,
                    markeredgecolor="white")
            label_end(ax, xs, ys, algo, SERIES[k], nudge[col].get(algo, 0))
        ax.set_xlabel("Junctions in the synthetic city")
        ax.set_ylabel(ylabel)
        ax.set_title(f"E1: {title.lower()} as the city grows", loc="left", fontsize=11,
                     color=INK)
        ax.set_xlim(right=max(int(r["junctions"]) for r in rows) * 1.14)
    fig.tight_layout()
    fig.savefig(OUT / "chart_e1_routing.png")
    plt.close(fig)


def chart_e2() -> None:
    rows = read("e2_queues.csv")
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for k, name in enumerate(["binary heap", "sorted list"]):
        pts = sorted((int(r["n"]), float(r["time_ms"])) for r in rows if r["structure"] == name)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        ax.plot(xs, ys, color=SERIES[k], linewidth=2, marker="o", markersize=5,
                markeredgecolor="white")
        label_end(ax, xs, ys, name, SERIES[k])
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Items pushed then popped (log scale)")
    ax.set_ylabel("Time in ms (log scale)")
    ax.set_title("E2: binary heap vs sorted list", loc="left", fontsize=11, color=INK)
    fig.savefig(OUT / "chart_e2_queues.png")
    plt.close(fig)


def chart_e3(name: str = "e3_strategies.csv", out: str = "chart_e3_strategies.png",
             title: str = "E3: dispatch strategies, synthetic city (median of 10 seeds)") -> None:
    rows = read(name)
    if not rows:
        return
    scenarios = list(dict.fromkeys(r["scenario"] for r in rows))
    measures = [("mean_response_min", "Mean response (min)"),
                ("critical_mean_min", "Critical response (min)")]
    fig, axes = plt.subplots(2, len(scenarios), figsize=(3.0 * len(scenarios), 6.0),
                             squeeze=False)
    for col, scenario in enumerate(scenarios):
        group = [r for r in rows if r["scenario"] == scenario]
        names = [r["strategy"].upper() for r in group]
        for row, (key, label) in enumerate(measures):
            ax = axes[row][col]
            vals = [float(r[key]) for r in group]
            bars = ax.bar(names, vals, color=SERIES[0], width=0.62)
            best = min(vals)
            for bar, v in zip(bars, vals, strict=True):
                if abs(v - best) < 1e-9:
                    bar.set_color(SERIES[2])
                ax.text(bar.get_x() + bar.get_width() / 2, v, f"{v:.1f}", ha="center",
                        va="bottom", fontsize=8, color=INK)
            ax.grid(axis="x", visible=False)
            ax.set_ylim(0, max(vals) * 1.15)
            if row == 0:
                ax.set_title(scenario, fontsize=10, color=INK)
            if col == 0:
                ax.set_ylabel(label)
    fig.suptitle(title + "  ·  green = best", x=0.01, ha="left", fontsize=11, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / out)
    plt.close(fig)


def chart_e4() -> None:
    rows = read("e4_hungarian.csv")
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for k, (key, name) in enumerate([("ours_ms", "our Hungarian (Python)"),
                                     ("scipy_ms", "SciPy (compiled)")]):
        xs = [int(r["n"]) for r in rows]
        ys = [float(r[key]) for r in rows]
        ax.plot(xs, ys, color=SERIES[k], linewidth=2, marker="o", markersize=5,
                markeredgecolor="white")
        label_end(ax, xs, ys, name, SERIES[k])
    ax.set_yscale("log")
    ax.set_xlabel("Cost matrix size n (n x n)")
    ax.set_ylabel("Time in ms (log scale)")
    ax.set_title("E4: same optimal total, different speed", loc="left", fontsize=11, color=INK)
    fig.savefig(OUT / "chart_e4_hungarian.png")
    plt.close(fig)


def chart_e5() -> None:
    rows = read("e5_profile.csv")
    if not rows:
        return
    cases = [("lahore", "shortage", "v5"), ("lahore", "standard", "v5"),
             ("synthetic", "shortage", "v5"), ("lahore", "standard", "v4")]
    labels, before, after = [], [], []
    for city, scenario, key in cases:
        b = [float(r["compute_s"]) for r in rows if r["label"] == "before" and
             (r["city"], r["scenario"], r["strategy"]) == (city, scenario, key)]
        a = [float(r["compute_s"]) for r in rows if r["label"] == "after" and
             (r["city"], r["scenario"], r["strategy"]) == (city, scenario, key)]
        if b and a:
            labels.append(f"{key.upper()} {city}\n{scenario}")
            before.append(b[-1])
            after.append(a[-1])
    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    xs = range(len(labels))
    ax.bar([x - 0.2 for x in xs], before, width=0.38, color=SERIES[1], label="before",
           edgecolor="white", linewidth=2)
    ax.bar([x + 0.2 for x in xs], after, width=0.38, color=SERIES[0], label="after",
           edgecolor="white", linewidth=2)
    for x, b, a in zip(xs, before, after, strict=True):
        ax.text(x - 0.2, b, f"{b:.2f}", ha="center", va="bottom", fontsize=8, color=INK)
        ax.text(x + 0.2, a, f"{a:.2f}", ha="center", va="bottom", fontsize=8, color=INK)
    ax.set_xticks(list(xs), labels, fontsize=8.5)
    ax.set_ylabel("Dispatch compute per run (s)")
    ax.legend(frameon=False)
    ax.grid(axis="x", visible=False)
    ax.set_title("E5: profiling-led optimisation (identical decisions)", loc="left",
                 fontsize=11, color=INK)
    fig.savefig(OUT / "chart_e5_profile.png")
    plt.close(fig)


def chart_e6() -> None:
    rows = read("e6_aging.csv")
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    xs = [float(r["aging_min"]) for r in rows]
    for k, (key, name) in enumerate([("low_wait_min", "low-severity wait"),
                                     ("critical_mean_min", "critical response")]):
        ys = [float(r[key]) for r in rows]
        ax.plot(xs, ys, color=SERIES[k], linewidth=2, marker="o", markersize=5,
                markeredgecolor="white")
        label_end(ax, xs, ys, name, SERIES[k])
    ax.set_xlabel("Aging period in minutes (0 = no aging)")
    ax.set_ylabel("Minutes (mean of 10 seeds)")
    ax.set_title("E6: effect of aging under shortage (V5)", loc="left", fontsize=11, color=INK)
    fig.savefig(OUT / "chart_e6_aging.png")
    plt.close(fig)


def chart_e7() -> None:
    rows = read("e7_preposition.csv")
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for k, city in enumerate(["synthetic", "lahore"]):
        groups: dict[float, list[float]] = defaultdict(list)
        for r in rows:
            if r["city"] == city:
                groups[float(r["interval_min"])].append(float(r["mean_response_min"]))
        xs = sorted(groups)
        ys = [statistics.mean(groups[x]) for x in xs]
        ax.plot(xs, ys, color=SERIES[k], linewidth=2, marker="o", markersize=5,
                markeredgecolor="white")
        label_end(ax, xs, ys, city, SERIES[k])
    ax.set_xlabel("Re-planning interval in minutes (0 = no pre-positioning, i.e. V5)")
    ax.set_ylabel("Mean response (min, 5 seeds)")
    ax.set_title("E7: k-means pre-positioning (standard day)", loc="left", fontsize=11,
                 color=INK)
    fig.savefig(OUT / "chart_e7_preposition.png")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for fn in (flow_dispatch, flow_astar, flow_hungarian, architecture, class_diagram,
               sequence_incident, chart_e1, chart_e2, chart_e3, chart_e4, chart_e5, chart_e6,
               chart_e7):
        print(fn.__name__)
        fn()
    chart_e3("e3_lahore.csv", "chart_e3_lahore.png",
             "E3: dispatch strategies on real Lahore roads (median of 3 seeds)")
    print(f"Figures written to {OUT}")


if __name__ == "__main__":
    sys.exit(main())
