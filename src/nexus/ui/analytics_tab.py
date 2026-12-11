"""Analytics tab: run history (SQLite), report export and strategy comparison.

Left: save the current run, list saved runs, see the SQL breakdown of a run
by incident type, export the after-action report (HTML) or the incident table
(CSV). Right: run all dispatch strategies on the same incidents and compare
them (experiment E3), on a worker thread.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pyqtgraph as pg
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from nexus.analytics import benchmark
from nexus.analytics.report import export_csv, export_html
from nexus.dispatch.strategies import STRATEGIES
from nexus.errors import NexusError
from nexus.persistence.repository import Repository
from nexus.simulation.engine import SimulationEngine
from nexus.simulation.scenarios import SCENARIOS
from nexus.ui import theme
from nexus.ui.lab import SERIES_COLOR, BenchmarkWorker, cell, section, style_plot
from nexus.ui.panels.command_panels import setup_table

MEASURES = [
    ("mean_response_min", "Mean response"),
    ("critical_mean_min", "Critical mean"),
    ("p95_response_min", "95th percentile"),
]


def _min(value: float | None) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{value:.1f}"


class AnalyticsTab(QWidget):
    """The Analytics tab."""

    message = Signal(str, str)
    runSaved = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.repository: Repository | None = None
        self.engine: SimulationEngine | None = None
        self.city = "synthetic"
        self.scenario = "standard"
        self.seed = 2026
        self.last_comparison: list[dict[str, Any]] = []
        self._thread: QThread | None = None
        self._worker: BenchmarkWorker | None = None

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._build_history())
        splitter.addWidget(self._build_comparison())
        splitter.setSizes([700, 800])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.addWidget(splitter)

    # -------------------------------------------------------------- layout
    def _build_history(self) -> QWidget:
        frame, body = section("Run history (SQLite)")
        row = QHBoxLayout()
        self.save_button = QPushButton("Save current run")
        self.save_button.setObjectName("Primary")
        self.html_button = QPushButton("Export report…")
        self.csv_button = QPushButton("Export CSV…")
        self.delete_button = QPushButton("Delete")
        for button in (self.save_button, self.html_button, self.csv_button):
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(self.delete_button)
        body.addLayout(row)
        self.runs_table = QTableWidget(0, 7)
        setup_table(
            self.runs_table,
            ["Run", "Saved (UTC)", "City", "Scenario", "Strategy", "Incidents", "Mean (min)"],
        )
        body.addWidget(self.runs_table, 3)
        caption = QLabel("Selected run: mean response by incident type (SQL GROUP BY)")
        caption.setObjectName("PanelTitle")
        body.addWidget(caption)
        self.type_table = QTableWidget(0, 3)
        setup_table(
            self.type_table,
            ["Incident type", "Incidents", "Mean response (min)"],
            selectable=False,
        )
        body.addWidget(self.type_table, 2)

        self.save_button.clicked.connect(self.save_current)
        self.html_button.clicked.connect(lambda: self.export("html"))
        self.csv_button.clicked.connect(lambda: self.export("csv"))
        self.delete_button.clicked.connect(self.delete_selected)
        self.runs_table.itemSelectionChanged.connect(self._show_selected)
        return frame

    def _build_comparison(self) -> QWidget:
        frame, body = section("Strategy comparison (same incidents for every strategy)")
        row = QHBoxLayout()
        self.compare_scenario = QComboBox()
        for key, scenario in SCENARIOS.items():
            if key not in ("repeated", "large"):
                self.compare_scenario.addItem(scenario.name, key)
        self.seeds_box = QSpinBox()
        self.seeds_box.setRange(1, 10)
        self.seeds_box.setValue(3)
        self.seeds_box.setSuffix(" seeds")
        self.compare_button = QPushButton("Compare V1–V5")
        self.compare_button.setObjectName("Primary")
        row.addWidget(self.compare_scenario, 1)
        row.addWidget(self.seeds_box)
        row.addWidget(self.compare_button)
        body.addLayout(row)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setMaximumHeight(6)
        body.addWidget(self.progress)
        self.plot = pg.PlotWidget()
        style_plot(self.plot, "Dispatch strategy", "Minutes (median over seeds)")
        self.plot.setMinimumHeight(240)
        body.addWidget(self.plot, 3)
        self.compare_table = QTableWidget(0, 8)
        setup_table(
            self.compare_table,
            [
                "Strategy",
                "Mean",
                "P95",
                "Critical",
                "Critical P95",
                "Low wait",
                "Explored",
                "Compute (ms)",
            ],
            selectable=False,
        )
        body.addWidget(self.compare_table, 2)
        self.compare_note = QLabel(
            "Times in minutes. Each strategy gets the identical incident stream for each seed."
        )
        self.compare_note.setObjectName("Muted")
        self.compare_note.setWordWrap(True)
        body.addWidget(self.compare_note)
        self.compare_button.clicked.connect(self.run_comparison)
        return frame

    # -------------------------------------------------------------- history
    def set_context(self, engine: SimulationEngine, city: str, scenario: str, seed: int) -> None:
        """Track the live run (what Save and Export act on)."""
        self.engine, self.city, self.scenario, self.seed = engine, city, scenario, seed
        index = self.compare_scenario.findData(scenario)
        if index >= 0:
            self.compare_scenario.setCurrentIndex(index)

    def refresh_runs(self) -> None:
        """Reload the run-history table from the database."""
        table = self.runs_table
        table.setRowCount(0)
        if self.repository is None:
            return
        runs = self.repository.list_runs()
        table.setRowCount(len(runs))
        for r, run in enumerate(runs):
            mean = None if run.mean_response_s is None else run.mean_response_s / 60
            values = [
                f"#{run.id}",
                run.created_at[:16].replace("T", " "),
                run.city,
                run.scenario,
                run.strategy.upper(),
                str(run.incidents),
                _min(mean),
            ]
            for c, value in enumerate(values):
                item = cell(value, numeric=c >= 5)
                item.setData(Qt.ItemDataRole.UserRole, run.id)
                table.setItem(r, c, item)

    def selected_run(self) -> int | None:
        """Id of the run selected in the history table."""
        items = self.runs_table.selectedItems()
        return int(items[0].data(Qt.ItemDataRole.UserRole)) if items else None

    def save_current(self) -> int | None:
        """Save the live run to the database."""
        if self.repository is None or self.engine is None:
            self.message.emit("error", "The run history is not available.")
            return None
        try:
            run_id = self.repository.save_run(
                self.engine, city=self.city, scenario=self.scenario, seed=self.seed
            )
        except NexusError as exc:
            self.message.emit("error", exc.user_message)
            return None
        self.refresh_runs()
        self.runs_table.selectRow(0)
        self.message.emit("info", f"Run saved as #{run_id}.")
        self.runSaved.emit(run_id)
        return run_id

    def delete_selected(self) -> None:
        """Delete the selected saved run."""
        run_id = self.selected_run()
        if run_id is None or self.repository is None:
            return
        self.repository.delete_run(run_id)
        self.refresh_runs()
        self.type_table.setRowCount(0)
        self.runSaved.emit(run_id)

    def _show_selected(self) -> None:
        run_id = self.selected_run()
        table = self.type_table
        table.setRowCount(0)
        if run_id is None or self.repository is None:
            return
        rows = self.repository.response_by_type(run_id)
        table.setRowCount(len(rows))
        for r, (kind, count, mean) in enumerate(rows):
            values = [
                kind.replace("_", " ").capitalize(),
                str(count),
                _min(None if mean is None else mean / 60),
            ]
            for c, value in enumerate(values):
                table.setItem(r, c, cell(value, numeric=c > 0))

    def export(self, kind: str, path: Path | None = None) -> Path | None:
        """Export the live run as an HTML report or a CSV file."""
        if self.engine is None:
            return None
        if path is None:
            suffix = "html" if kind == "html" else "csv"
            name, _ = QFileDialog.getSaveFileName(
                self,
                "Export after-action report" if kind == "html" else "Export incidents",
                f"nexus_{self.scenario}.{suffix}",
                "HTML report (*.html)" if kind == "html" else "CSV file (*.csv)",
            )
            if not name:
                return None
            path = Path(name)
        try:
            if kind == "html":
                export_html(self.engine, path, city=self.city, scenario=self.scenario)
            else:
                export_csv(self.engine, path)
        except NexusError as exc:
            self.message.emit("error", exc.user_message)
            return None
        self.message.emit("info", f"Exported {path.name}.")
        return path

    # -------------------------------------------------------------- comparison
    def run_comparison(self) -> None:
        """Run E3 for the chosen scenario on a worker thread."""
        if self._thread is not None and self._thread.isRunning():
            return
        scenario = str(self.compare_scenario.currentData())
        seeds = tuple(range(2026, 2026 + self.seeds_box.value()))
        city = self.city

        def job(progress: Any) -> list[dict[str, Any]]:
            rows = benchmark.strategy_experiment((scenario,), None, seeds, city, progress)
            return benchmark.summarise_strategies(rows)

        self._thread = QThread(self)
        self._worker = BenchmarkWorker(job)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self.show_comparison)
        self._worker.failed.connect(lambda text: self.message.emit("warning", text))
        self._worker.done.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(lambda: self.compare_button.setEnabled(True))
        self.compare_button.setEnabled(False)
        self.progress.setRange(0, 0)
        self._thread.start()

    def comparison_running(self) -> bool:
        """Whether a comparison is running."""
        return self._thread is not None and self._thread.isRunning()

    def shutdown(self) -> None:
        """Stop a running comparison (window closing)."""
        if self.comparison_running():
            assert self._worker is not None and self._thread is not None
            self._worker.cancelled = True
            self._thread.quit()
            self._thread.wait(15_000)

    def _on_progress(self, done: int, total: int) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)

    def show_comparison(self, rows: list[dict[str, Any]]) -> None:
        """Draw grouped bars (one colour per measure) and fill the table."""
        self.progress.setRange(0, 1)
        self.progress.setValue(1)
        order = list(STRATEGIES)
        rows = sorted(rows, key=lambda r: order.index(r["strategy"]))
        self.last_comparison = rows
        self.plot.clear()
        item = self.plot.getPlotItem()
        if item.legend is not None:
            item.legend.scene().removeItem(item.legend)
            item.legend = None
        legend = item.addLegend(offset=(10, 8), labelTextColor=theme.TEXT, brush=theme.PANEL)
        width = 0.26
        for k, (key, label) in enumerate(MEASURES):
            heights = [0.0 if math.isnan(r[key]) else r[key] for r in rows]
            xs = [i + (k - 1) * (width + 0.02) for i in range(len(rows))]
            bars = pg.BarGraphItem(
                x=xs,
                height=heights,
                width=width,
                brush=SERIES_COLOR[k],
                pen=pg.mkPen(theme.PANEL, width=2),
            )
            self.plot.addItem(bars)
            legend.addItem(bars, label)
        tallest = max((r[k] for r in rows for k, _ in MEASURES if not math.isnan(r[k])), default=1)
        item.setYRange(0, tallest * 1.35, padding=0)  # headroom so the legend never covers a bar
        axis = item.getAxis("bottom")
        axis.setTicks([[(i, r["strategy"].upper()) for i, r in enumerate(rows)]])
        table = self.compare_table
        table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            values = [
                f"{row['strategy'].upper()}  {STRATEGIES[row['strategy']].label}",
                _min(row["mean_response_min"]),
                _min(row["p95_response_min"]),
                _min(row["critical_mean_min"]),
                _min(row["critical_p95_min"]),
                _min(row["low_wait_min"]),
                f"{row['explored']:,.0f}",
                f"{row['compute_ms']:,.0f}",
            ]
            for c, value in enumerate(values):
                table.setItem(r, c, cell(value, numeric=c > 0))
