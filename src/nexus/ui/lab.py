"""Algorithm Lab: watch the route searches work, and run the benchmarks.

Left: a sandbox copy of the city. Click two junctions to set start and goal,
or switch to *Block road* and click roads to close them (only in the sandbox;
the live simulation is not affected). Then step through BFS, Dijkstra or A* one
junction at a time, play it, or jump to the end.

Right: the experiments from ``nexus.analytics.benchmark``. They run on a
``QThread`` so the window keeps responding (GUI-10), report progress through a
signal and can be cancelled.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from typing import Any

import pyqtgraph as pg
from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from nexus.algorithms import routing
from nexus.algorithms.routing import RouteResult, SearchGenerator
from nexus.analytics import benchmark
from nexus.domain.network import RoadNetwork
from nexus.ui import theme
from nexus.ui.map_view import MODE_INCIDENT, MODE_ROAD, CityMapView
from nexus.ui.panels.command_panels import panel, setup_table

# Categorical slots 1-3 of the validated dark palette (checked on theme.PANEL).
ALGORITHM_COLOR = {"BFS": "#338ced", "Dijkstra": "#e76624", "A*": "#00a888"}
SERIES_COLOR = ["#338ced", "#e76624", "#00a888"]
FRONTIER_COLOR = "#8B97A6"
PATH_COLOR = "#F2F5F8"
START_COLOR = "#FFFFFF"
GOAL_COLOR = "#F04B4B"

ALGORITHM_NOTES = {
    "BFS": (
        "Breadth-first search expands junctions in order of the number of roads from "
        "the start. It ignores road length and speed, so its route has the fewest "
        "turns, not the shortest time."
    ),
    "Dijkstra": (
        "Dijkstra expands the junction with the smallest travel time so far (a binary "
        "heap holds the frontier). The first time it settles the goal, that time is "
        "optimal. The frontier grows as a circle around the start."
    ),
    "A*": (
        "A* adds an estimate of the time still to go: straight-line distance at the "
        "top road speed. The estimate never overestimates, so the route is as good as "
        "Dijkstra's, but the search leans towards the goal and settles fewer junctions."
    ),
}

STEPS_PER_TICK = {"Slow": 1, "Medium": 6, "Fast": 30, "Very fast": 150}
# Cancel is checked between sizes, and the sorted list is O(n^2): 200,000 items took
# minutes and made Cancel and closing the window hang (D-009). 20,000 takes ~3 s.
E2_SIZES = (1_000, 5_000, 10_000, 20_000)


class CancelledError(Exception):
    """Raised inside a benchmark when the user presses Cancel."""


class BenchmarkWorker(QObject):
    """Runs one experiment function on a worker thread."""

    progress = Signal(int, int)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, job: Callable[[Callable[[int, int], None]], Any]) -> None:
        super().__init__()
        self._job = job
        self.cancelled = False

    def run(self) -> None:
        """Run the job, reporting progress, and emit the result (or the error)."""
        try:
            self.done.emit(self._job(self._report))
        except CancelledError:
            self.failed.emit("Benchmark cancelled.")
        except Exception as exc:  # noqa: BLE001 - shown to the user, never crashes the UI
            self.failed.emit(f"Benchmark failed: {exc}")

    def _report(self, done: int, total: int) -> None:
        if self.cancelled:
            raise CancelledError
        self.progress.emit(done, total)


def section(title: str) -> tuple[QFrame, QVBoxLayout]:
    """Build a titled panel and return it with the layout to fill."""
    body = QWidget()
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    return panel(title, body), layout


def cell(text: str, *, numeric: bool = False) -> QTableWidgetItem:
    """Make a read-only table cell; numbers are right-aligned so digits line up."""
    item = QTableWidgetItem(text)
    if numeric:
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return item


def style_plot(plot: pg.PlotWidget, x_label: str, y_label: str) -> None:
    """Apply the dark theme: recessive axes and grid, labels in text colours."""
    plot.setBackground(theme.PANEL)
    item = plot.getPlotItem()
    item.showGrid(x=True, y=True, alpha=0.12)
    for side in ("left", "bottom"):
        axis = item.getAxis(side)
        axis.setPen(pg.mkPen(theme.BORDER))
        axis.setTextPen(pg.mkPen(theme.MUTED))
    item.setLabel("bottom", x_label, color=theme.MUTED)
    item.setLabel("left", y_label, color=theme.MUTED)


class AlgorithmLab(QWidget):
    """The Algorithm Lab tab."""

    message = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self.network: RoadNetwork | None = None
        self.source: int | None = None
        self.goal: int | None = None
        self._picking_goal = False
        self._gen: SearchGenerator | None = None
        self._settled: list[int] = []
        self._frontier: set[int] = set()
        self._current: int | None = None
        self.result: RouteResult | None = None
        self.steps = 0
        self._thread: QThread | None = None
        self._worker: BenchmarkWorker | None = None
        self._experiment = ""
        self.last_rows: list[dict[str, Any]] = []
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._tick)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._build_map_side())
        splitter.addWidget(self._build_controls_side())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.addWidget(splitter)

    # -------------------------------------------------------------- layout
    def _build_map_side(self) -> QWidget:
        frame, body = section("Sandbox city")
        tools = QHBoxLayout()
        self.pick_button = QPushButton("Pick start / goal")
        self.block_button = QPushButton("Block road")
        group = QButtonGroup(self)
        for button in (self.pick_button, self.block_button):
            button.setCheckable(True)
            group.addButton(button)
            tools.addWidget(button)
        self.pick_button.setChecked(True)
        self.random_button = QPushButton("Random pair")
        self.clear_button = QPushButton("Clear blocks")
        self.fit_button = QPushButton("Fit")
        for button in (self.random_button, self.clear_button):
            tools.addWidget(button)
        tools.addStretch(1)
        self.hint = QLabel("Click a junction to set the start, then another for the goal.")
        self.hint.setObjectName("Muted")
        tools.addWidget(self.hint)
        tools.addWidget(self.fit_button)
        body.addLayout(tools)

        self.map = CityMapView(show_legend=False)
        self.map.set_mode(MODE_INCIDENT)
        body.addWidget(self.map, 1)

        self.pick_button.clicked.connect(lambda: self.map.set_mode(MODE_INCIDENT))
        self.block_button.clicked.connect(lambda: self.map.set_mode(MODE_ROAD))
        self.random_button.clicked.connect(self.random_pair)
        self.clear_button.clicked.connect(self.clear_blocks)
        self.fit_button.clicked.connect(self.map.fit)
        self.map.nodeClicked.connect(self.pick_node)
        self.map.roadClicked.connect(self.toggle_block)
        return frame

    def _build_controls_side(self) -> QWidget:
        side = QSplitter(Qt.Orientation.Vertical)

        frame, body = section("Search visualiser")
        row = QHBoxLayout()
        self.algorithm_box = QComboBox()
        for name in routing.ALGORITHMS:
            self.algorithm_box.addItem(name, name)
        self.algorithm_box.setCurrentIndex(self.algorithm_box.findData("A*"))
        self.speed_box = QComboBox()
        for label in STEPS_PER_TICK:
            self.speed_box.addItem(label, label)
        self.speed_box.setCurrentIndex(1)
        self.step_button = QPushButton("Next step")
        self.play_button = QPushButton("Play")
        self.play_button.setObjectName("Primary")
        self.complete_button = QPushButton("Complete")
        self.reset_button = QPushButton("Reset")
        row.addWidget(self.algorithm_box)
        row.addWidget(self.speed_box)
        for button in (self.step_button, self.play_button, self.complete_button):
            row.addWidget(button)
        row.addWidget(self.reset_button)
        body.addLayout(row)

        stats = QGridLayout()
        self.stat_labels: dict[str, QLabel] = {}
        for i, (key, caption) in enumerate(
            (
                ("explored", "Junctions settled"),
                ("frontier", "Frontier size"),
                ("cost", "Route time"),
                ("hops", "Roads in route"),
            )
        ):
            caption_label = QLabel(caption)
            caption_label.setObjectName("KpiLabel")
            value = QLabel("-")
            value.setObjectName("KpiValue")
            stats.addWidget(caption_label, 0, i)
            stats.addWidget(value, 1, i)
            self.stat_labels[key] = value
        body.addLayout(stats)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setObjectName("Muted")
        body.addWidget(self.note)

        compare_row = QHBoxLayout()
        compare_title = QLabel("All three on this start and goal")
        compare_title.setObjectName("PanelTitle")
        compare_row.addWidget(compare_title)
        compare_row.addStretch(1)
        self.compare_button = QPushButton("Compare")
        compare_row.addWidget(self.compare_button)
        body.addLayout(compare_row)
        self.compare_table = QTableWidget(0, 6)
        setup_table(
            self.compare_table,
            ["Algorithm", "Settled", "Route time", "Roads", "Time (ms)", "Peak memory"],
        )
        self.compare_table.setMinimumHeight(140)
        body.addWidget(self.compare_table)
        side.addWidget(frame)

        bench, bench_body = section("Benchmarks")
        row = QHBoxLayout()
        self.experiment_box = QComboBox()
        self.experiment_box.addItem("E1  Route search as the city grows", "e1")
        self.experiment_box.addItem("E2  Binary heap vs sorted list", "e2")
        self.experiment_box.addItem("E4  Our Hungarian vs SciPy", "e4")
        self.run_button = QPushButton("Run")
        self.run_button.setObjectName("Primary")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        row.addWidget(self.experiment_box, 1)
        row.addWidget(self.run_button)
        row.addWidget(self.cancel_button)
        bench_body.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setMaximumHeight(6)
        bench_body.addWidget(self.progress)
        self.plot = pg.PlotWidget()
        style_plot(self.plot, "", "")
        self.plot.setMinimumHeight(200)
        bench_body.addWidget(self.plot, 1)
        self.bench_table = QTableWidget(0, 0)
        setup_table(self.bench_table, [], selectable=False)
        bench_body.addWidget(self.bench_table, 1)
        self.bench_note = QLabel()
        self.bench_note.setObjectName("Muted")
        self.bench_note.setWordWrap(True)
        bench_body.addWidget(self.bench_note)
        side.addWidget(bench)
        side.setSizes([500, 450])

        self.algorithm_box.currentIndexChanged.connect(self.reset_search)
        self.step_button.clicked.connect(lambda: self.step(1))
        self.play_button.clicked.connect(self.toggle_play)
        self.complete_button.clicked.connect(self.complete)
        self.reset_button.clicked.connect(self.reset_search)
        self.compare_button.clicked.connect(self.compare)
        self.run_button.clicked.connect(self.run_benchmark)
        self.cancel_button.clicked.connect(self.cancel_benchmark)
        return side

    # -------------------------------------------------------------- sandbox
    @property
    def algorithm(self) -> str:
        """Name of the selected search algorithm."""
        return str(self.algorithm_box.currentData())

    def set_network(self, network: RoadNetwork) -> None:
        """Use a private copy of ``network``, so blocking roads here changes nothing else."""
        self.pause()
        self.network = network.copy()
        for u, v in list(self.network.closed_roads):
            self.network.reopen_road(u, v)
        self.map.set_network(self.network)
        self.random_pair()

    def random_pair(self) -> None:
        """Choose a start and goal far apart (a third of the city or more)."""
        if self.network is None:
            return
        seed = random.randrange(1_000_000)
        self.source, self.goal = benchmark.far_pairs(self.network, 1, seed)[0]
        self._picking_goal = False
        self.reset_search()

    def pick_node(self, node: int) -> None:
        """First click sets the start, the second the goal."""
        if self._picking_goal:
            self.goal = node
            self._picking_goal = False
            self.hint.setText("Goal set. Step through the search, or click to pick a new start.")
        else:
            self.source, self.goal = node, None
            self._picking_goal = True
            self.hint.setText("Start set. Now click the goal junction.")
        self.reset_search()

    def toggle_block(self, u: int, v: int) -> None:
        """Close an open road (or reopen a closed one) in the sandbox."""
        assert self.network is not None
        if self.network.is_open(u, v) or self.network.is_open(v, u):
            self.network.close_road(u, v)
        else:
            self.network.reopen_road(u, v)
        self.map.set_closed_roads(frozenset(self.network.closed_roads))
        self.reset_search()

    def clear_blocks(self) -> None:
        """Reopen every road closed in the sandbox."""
        if self.network is None:
            return
        for u, v in list(self.network.closed_roads):
            self.network.reopen_road(u, v)
        self.map.set_closed_roads(frozenset())
        self.reset_search()

    # -------------------------------------------------------------- search
    def reset_search(self) -> None:
        """Start the selected search again from the beginning."""
        self.pause()
        self._gen = None
        self._settled = []
        self._frontier = set()
        self._current = None
        self.result = None
        self.steps = 0
        if self.network is not None and self.source is not None and self.goal is not None:
            steps = routing.ALGORITHMS[self.algorithm]
            self._gen = steps(self.network, self.source, self.goal, 0.0)
        self.note.setText(ALGORITHM_NOTES[self.algorithm])
        self._redraw()

    def step(self, count: int = 1) -> bool:
        """Advance the search ``count`` iterations; return False once it has finished."""
        if self._gen is None or self.result is not None:
            return False
        for _ in range(count):
            try:
                s = next(self._gen)
            except StopIteration as stop:
                self.result = stop.value
                self.pause()
                break
            self.steps += 1
            self._current = s.current
            self._settled.append(s.current)
            self._frontier.discard(s.current)
            self._frontier.update(s.discovered)
        self._redraw()
        return self.result is None

    def complete(self) -> None:
        """Run the search to the end."""
        while self.step(5_000):
            pass

    def toggle_play(self) -> None:
        """Play or pause the animation."""
        if self._timer.isActive():
            self.pause()
        elif self._gen is not None and self.result is None:
            self._timer.start()
            self.play_button.setText("Pause")

    def pause(self) -> None:
        """Stop the animation."""
        self._timer.stop()
        self.play_button.setText("Play")

    def _tick(self) -> None:
        self.step(STEPS_PER_TICK[str(self.speed_box.currentData())])

    def _redraw(self) -> None:
        color = ALGORITHM_COLOR[self.algorithm]
        self.map.set_points("settled", self._settled, color, 4.0, 30)
        self.map.set_points("frontier", list(self._frontier), FRONTIER_COLOR, 3.0, 31)
        path = self.result.path if self.result is not None and self.result.found else []
        self.map.set_path("route", list(path), PATH_COLOR, 3.5, 33)
        ends = [n for n in (self.source,) if n is not None]
        self.map.set_points("start", ends, START_COLOR, 13.0, 40, ring=theme.MAP_BG)
        goal = [n for n in (self.goal,) if n is not None]
        self.map.set_points("goal", goal, GOAL_COLOR, 13.0, 40, ring=theme.MAP_BG)

        labels = self.stat_labels
        labels["explored"].setText(f"{len(self._settled):,}")
        labels["frontier"].setText(f"{len(self._frontier):,}")
        if self.result is None:
            labels["cost"].setText("-")
            labels["hops"].setText("-")
        elif self.result.found:
            labels["cost"].setText(f"{self.result.cost_s / 60:.1f} min")
            labels["hops"].setText(str(len(self.result.path) - 1))
        else:
            labels["cost"].setText("No route")
            labels["hops"].setText("-")
        running = self._gen is not None and self.result is None
        for button in (self.step_button, self.play_button, self.complete_button):
            button.setEnabled(running)

    def compare(self) -> None:
        """Run all three algorithms on the current start and goal and tabulate them."""
        if self.network is None or self.source is None or self.goal is None:
            self.message.emit("warning", "Pick a start and a goal first.")
            return
        rows = benchmark.compare_routing(self.network, self.source, self.goal)
        table = self.compare_table
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            found = not math.isnan(row["cost_min"])
            values = [
                row["algorithm"],
                f"{row['explored']:,}",
                f"{row['cost_min']:.2f} min" if found else "no route",
                str(row["hops"]) if found else "-",
                f"{row['time_ms']:.2f}",
                f"{row['peak_kb']:.0f} KB",
            ]
            for c, value in enumerate(values):
                table.setItem(r, c, cell(value, numeric=c > 0))

    # -------------------------------------------------------------- benchmarks
    def benchmark_running(self) -> bool:
        """Whether an experiment is running on the worker thread."""
        return self._thread is not None and self._thread.isRunning()

    def run_benchmark(self) -> None:
        """Start the selected experiment on a worker thread."""
        if self.benchmark_running():
            return
        key = str(self.experiment_box.currentData())
        extra = []
        if self.network is not None and len(self.network) > 1_100:
            extra = [(self.network.name, self.network.copy())]
        jobs: dict[str, Callable[[Callable[[int, int], None]], Any]] = {
            "e1": lambda p: benchmark.summarise_routing(
                benchmark.routing_experiment(
                    sizes=(10, 20, 32, 45), pairs_per_size=8, extra=extra, progress=p
                )
            ),
            "e2": lambda p: benchmark.queue_experiment(sizes=E2_SIZES, progress=p),
            "e4": lambda p: benchmark.hungarian_experiment(progress=p),
        }
        self.start_job(key, jobs[key])

    def start_job(self, key: str, job: Callable[[Callable[[int, int], None]], Any]) -> None:
        """Run ``job`` on a worker thread and show its rows when it finishes."""
        self._experiment = key
        self._thread = QThread(self)
        self._worker = BenchmarkWorker(job)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self._on_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.done.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self.run_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        self.progress.setRange(0, 0)
        self.bench_note.setText("Running on a background thread - the window stays usable.")
        self._thread.start()

    def cancel_benchmark(self) -> None:
        """Ask the running experiment to stop at its next progress report."""
        if self._worker is not None:
            self._worker.cancelled = True

    def shutdown(self) -> None:
        """Stop the animation and any running experiment (called when the window closes)."""
        self.pause()
        if self.benchmark_running():
            self.cancel_benchmark()
            assert self._thread is not None
            self._thread.quit()
            self._thread.wait(10_000)

    def _on_progress(self, done: int, total: int) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)

    def _finish(self) -> None:
        self.run_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        self._worker = None

    def _on_failed(self, text: str) -> None:
        self._finish()
        self.bench_note.setText(text)
        self.message.emit("warning", text)

    def _on_done(self, rows: list[dict[str, Any]]) -> None:
        self._finish()
        self.last_rows = rows
        self.show_rows(self._experiment, rows)

    def show_rows(self, key: str, rows: list[dict[str, Any]]) -> None:
        """Chart and tabulate the rows of one experiment."""
        self.plot.clear()
        item = self.plot.getPlotItem()
        if item.legend is not None:
            item.legend.scene().removeItem(item.legend)
            item.legend = None
        item.addLegend(offset=(10, 8), labelTextColor=theme.TEXT, brush=theme.PANEL)
        if key == "e1":
            style_plot(self.plot, "Junctions in the city", "Junctions settled (median)")
            item.setLogMode(x=False, y=False)
            groups = ["BFS", "Dijkstra", "A*"]
            series = {
                g: [(r["junctions"], r["explored"]) for r in rows if r["algorithm"] == g]
                for g in groups
            }
            columns = ["city", "algorithm", "explored", "time_ms", "peak_kb", "cost_min"]
            note = "Median of 8 start/goal pairs per city, each a third of the city apart or more."
        elif key == "e2":
            style_plot(self.plot, "Items pushed then popped (log)", "Time in ms (log)")
            item.setLogMode(x=True, y=True)
            groups = ["binary heap", "sorted list"]
            series = {
                g: [(r["n"], r["time_ms"]) for r in rows if r["structure"] == g] for g in groups
            }
            columns = ["n", "structure", "time_ms", "peak_kb"]
            note = (
                "Sorted-list insertion is O(n) but done by C code (memmove), so it wins "
                "until n is large; the heap's O(log n) is pure Python."
            )
        else:
            style_plot(self.plot, "Size of the cost matrix (n x n)", "Time in ms (log)")
            item.setLogMode(x=False, y=True)
            groups = ["ours", "scipy"]
            series = {g: [(r["n"], r[f"{g}_ms"]) for r in rows] for g in groups}
            columns = ["n", "ours_ms", "scipy_ms", "same_total"]
            note = "Same optimal total in every case; SciPy's compiled code is faster."
        for i, group in enumerate(groups):
            points = series[group]
            color = SERIES_COLOR[i]
            self.plot.plot(
                [p[0] for p in points],
                [max(p[1], 1e-6) for p in points],
                name=group,
                pen=pg.mkPen(color, width=2),
                symbol="o",
                symbolSize=8,
                symbolBrush=color,
                symbolPen=pg.mkPen(theme.PANEL, width=2),
            )
        self.bench_note.setText(note + f"   Python {benchmark.environment()['python']}.")
        table = self.bench_table
        table.clear()
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels([c.replace("_", " ") for c in columns])
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, column in enumerate(columns):
                value = row[column]
                text = f"{value:,.2f}" if isinstance(value, float) else str(value)
                table.setItem(r, c, cell(text, numeric=isinstance(value, (int, float))))
