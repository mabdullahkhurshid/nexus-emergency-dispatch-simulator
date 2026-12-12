"""Main window: top bar, KPI bar and the tabbed workspace."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from nexus import config
from nexus.algorithms.density import density_grid
from nexus.dispatch.strategies import STRATEGIES
from nexus.domain.models import IncidentType, Severity
from nexus.errors import PersistenceError
from nexus.persistence.repository import Repository, default_db_path
from nexus.simulation.frames import live_frame
from nexus.simulation.scenarios import SCENARIOS
from nexus.ui import theme
from nexus.ui.analytics_tab import AnalyticsTab
from nexus.ui.controller import SimulationController
from nexus.ui.lab import AlgorithmLab
from nexus.ui.map_view import MODE_INCIDENT, MODE_ROAD, MODE_SELECT, CityMapView
from nexus.ui.panels.command_panels import (
    ActivityFeed,
    ExplanationPanel,
    IncidentQueuePanel,
    KpiBar,
    UnitPanel,
    clock_text,
    panel,
)
from nexus.ui.replay import ReplayTab

PANEL_REFRESH_EVERY = 4  # refresh tables every 4th tick (200 ms); the map every tick
UNDO_TIP = "Undo the last road closure, or a reported incident no unit has been sent to (Ctrl+Z)"


class IncidentDialog(QDialog):
    """Ask for the type and severity of a manually reported incident."""

    def __init__(self, sector: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Report incident")
        form = QFormLayout(self)
        form.addRow(QLabel(f"Location: sector {sector:02d}"))
        self.kind = QComboBox()
        for kind in IncidentType:
            self.kind.addItem(
                {"traffic": "Traffic accident", "medical": "Medical emergency"}.get(
                    kind.value, kind.value.capitalize()
                ),
                kind,
            )
        self.severity = QComboBox()
        for sev in Severity:
            self.severity.addItem(sev.label, sev)
        self.severity.setCurrentIndex(1)
        form.addRow("Type", self.kind)
        form.addRow("Severity", self.severity)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)


class CommandCentre(QWidget):
    """Tab 1: live map plus queue, units, decision and activity panels."""

    def __init__(self) -> None:
        super().__init__()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        outer.addWidget(splitter)

        # ---- map with its tool row
        map_frame = QFrame()
        map_frame.setObjectName("Panel")
        map_layout = QVBoxLayout(map_frame)
        map_layout.setContentsMargins(8, 8, 8, 8)
        tools = QHBoxLayout()
        title = QLabel("Live city simulation")
        title.setObjectName("PanelTitle")
        tools.addWidget(title)
        self.city_label = QLabel("")
        self.city_label.setObjectName("Muted")
        tools.addWidget(self.city_label)
        tools.addStretch(1)
        self.mode_group = QButtonGroup(self)
        self.mode_buttons = {}
        for mode, text, tip in [
            (MODE_SELECT, "Select / pan", "Drag to pan, scroll to zoom, click an incident"),
            (MODE_ROAD, "Close / reopen road", "Click a road to close it (click again to reopen)"),
            (MODE_INCIDENT, "Report incident", "Click the map to report a new incident there"),
        ]:
            button = QPushButton(text)
            button.setCheckable(True)
            button.setToolTip(tip)
            self.mode_group.addButton(button)
            self.mode_buttons[mode] = button
            tools.addWidget(button)
        self.mode_buttons[MODE_SELECT].setChecked(True)
        self.heat_button = QPushButton("Heat map")
        self.heat_button.setCheckable(True)
        self.heat_button.setToolTip("Show where incidents have happened so far (density)")
        tools.addWidget(self.heat_button)
        self.fit_button = QPushButton("Fit")
        self.fit_button.setToolTip("Fit the whole city in view (F)")
        tools.addWidget(self.fit_button)
        map_layout.addLayout(tools)
        self.map = CityMapView()
        map_layout.addWidget(self.map, 1)
        splitter.addWidget(map_frame)

        # ---- right-hand panels
        right = QSplitter(Qt.Orientation.Vertical)
        self.queue = IncidentQueuePanel()
        self.units = UnitPanel()
        self.explanation = ExplanationPanel()
        self.feed = ActivityFeed()
        right.addWidget(panel("Incident priority queue", self.queue))
        right.addWidget(panel("Decision explanation", self.explanation))
        right.addWidget(panel("Units", self.units))
        right.addWidget(panel("Activity", self.feed))
        right.setSizes([230, 320, 210, 140])
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([980, 560])


class MainWindow(QMainWindow):
    """The NEXUS application window."""

    def __init__(
        self,
        controller: SimulationController | None = None,
        repository: Repository | None = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle("NEXUS - Emergency Operations Command Centre")
        self.resize(1600, 960)
        self.selected_incident: str | None = None
        self._tick_count = 0

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 10, 12, 8)
        root.setSpacing(10)
        root.addWidget(self._build_top_bar())
        self.kpis = KpiBar()
        root.addWidget(self.kpis)
        self.tabs = QTabWidget()
        self.centre = CommandCentre()
        self.tabs.addTab(self.centre, "Command Centre")
        self.lab = AlgorithmLab()
        self.tabs.addTab(self.lab, "Algorithm Lab")
        self._lab_city: tuple[str, int] | None = None
        self.replay = ReplayTab()
        self.tabs.addTab(self.replay, "Replay")
        self.analytics = AnalyticsTab()
        self.tabs.addTab(self.analytics, "Analytics")
        self.repository = repository or self._open_repository()
        self.replay.repository = self.repository
        self.analytics.repository = self.repository
        root.addWidget(self.tabs, 1)
        self.statusBar().setStyleSheet(f"color: {theme.MUTED};")

        self.controller = controller or SimulationController(self)
        self._connect()
        self._on_engine_reset(True)

    def _open_repository(self) -> Repository | None:
        try:
            return Repository(default_db_path())
        except PersistenceError as exc:
            self.statusBar().showMessage(exc.user_message, 10000)
            return None

    # -------------------------------------------------------------- layout
    def _build_top_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("Panel")
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(10)
        brand = QLabel("NEXUS")
        brand.setObjectName("Brand")
        row.addWidget(brand)
        subtitle = QLabel("Emergency Operations Command Centre")
        subtitle.setObjectName("Muted")
        row.addWidget(subtitle)
        row.addSpacing(14)
        self.status_pill = QLabel()
        row.addWidget(self.status_pill)
        self.clock = QLabel("Day 1  08:00:00")
        self.clock.setObjectName("Clock")
        row.addWidget(self.clock)
        row.addStretch(1)

        def labelled(text: str, widget: QWidget) -> None:
            label = QLabel(text)
            label.setObjectName("Muted")
            row.addWidget(label)
            row.addWidget(widget)

        self.scenario_box = QComboBox()
        for key, scenario in SCENARIOS.items():
            self.scenario_box.addItem(scenario.name, key)
            self.scenario_box.setItemData(
                self.scenario_box.count() - 1, scenario.purpose, Qt.ItemDataRole.ToolTipRole
            )
        labelled("Scenario", self.scenario_box)
        self.city_box = QComboBox()
        self.city_box.addItem("Synthetic city", "synthetic")
        self.city_box.addItem("Lahore (OpenStreetMap)", "lahore")
        labelled("City", self.city_box)
        self.strategy_box = QComboBox()
        for key, cls in STRATEGIES.items():
            self.strategy_box.addItem(f"{cls.version} - {cls.label}", key)
            self.strategy_box.setItemData(
                self.strategy_box.count() - 1, cls.description, Qt.ItemDataRole.ToolTipRole
            )
        labelled("Dispatch", self.strategy_box)
        self.speed_box = QComboBox()
        for speed in config.SIM_SPEED_CHOICES:
            self.speed_box.addItem(f"×{speed}", speed)
        labelled("Speed", self.speed_box)

        self.play_button = QPushButton("Start")
        self.play_button.setObjectName("Primary")
        self.play_button.setToolTip("Start / pause the simulation (Space)")
        self.reset_button = QPushButton("Reset")
        self.undo_button = QPushButton("Undo")
        self.undo_button.setToolTip(UNDO_TIP)
        self.redo_button = QPushButton("Redo")
        self.redo_button.setToolTip("Redo (Ctrl+Y)")
        for button in (self.play_button, self.reset_button, self.undo_button, self.redo_button):
            row.addWidget(button)
        return bar

    def _connect(self) -> None:
        c = self.controller
        c.frameReady.connect(self._on_frame)
        c.engineReset.connect(self._on_engine_reset)
        c.runStateChanged.connect(self._on_run_state)
        c.message.connect(self._on_message)

        self.play_button.clicked.connect(c.toggle)
        self.reset_button.clicked.connect(c.reset)
        self.undo_button.clicked.connect(c.undo)
        self.redo_button.clicked.connect(c.redo)
        self.scenario_box.setCurrentIndex(self.scenario_box.findData(c.scenario_key))
        self.city_box.setCurrentIndex(self.city_box.findData(c.city))
        self.strategy_box.setCurrentIndex(self.strategy_box.findData(c.strategy_key))
        self.speed_box.setCurrentIndex(self.speed_box.findData(c.speed))
        self.scenario_box.currentIndexChanged.connect(
            lambda: c.set_scenario(self.scenario_box.currentData())
        )
        self.city_box.currentIndexChanged.connect(lambda: c.set_city(self.city_box.currentData()))
        self.strategy_box.currentIndexChanged.connect(
            lambda: c.set_strategy(self.strategy_box.currentData())
        )
        self.speed_box.currentIndexChanged.connect(
            lambda: c.set_speed(self.speed_box.currentData())
        )

        centre = self.centre
        for mode, button in centre.mode_buttons.items():
            button.clicked.connect(lambda _=False, m=mode: centre.map.set_mode(m))
        centre.fit_button.clicked.connect(centre.map.fit)
        centre.map.roadClicked.connect(c.toggle_road)
        centre.map.nodeClicked.connect(self._report_incident_at)
        centre.map.incidentClicked.connect(self._select_incident)
        centre.queue.incidentSelected.connect(self._select_incident)
        self.lab.message.connect(self._on_message)
        self.replay.message.connect(self._on_message)
        self.analytics.message.connect(self._on_message)
        self.analytics.runSaved.connect(lambda _id: self.replay.refresh_sources())
        centre.heat_button.toggled.connect(lambda _on: self._update_heatmap())
        self.analytics.refresh_runs()

        for keys, action in (
            (QKeySequence(Qt.Key.Key_Space), c.toggle),
            (QKeySequence(QKeySequence.StandardKey.Undo), c.undo),
            (QKeySequence(QKeySequence.StandardKey.Redo), c.redo),
            (QKeySequence(Qt.Key.Key_F), centre.map.fit),
        ):
            QShortcut(keys, self).activated.connect(action)
        self._update_undo_buttons()
        self._on_run_state(False)

    # -------------------------------------------------------------- slots
    def _on_engine_reset(self, city_changed: bool) -> None:
        engine = self.controller.engine
        assert engine is not None
        if city_changed or self.centre.map.network is not engine.network:
            self.centre.map.set_network(engine.network)
        self.centre.feed.restart()
        self.replay.set_engine(engine)
        c = self.controller
        self.analytics.set_context(engine, c.city, c.scenario_key, c.seed)
        lab_city = (engine.network.name, len(engine.network))
        if lab_city != self._lab_city:  # the Lab keeps its sandbox until the city changes
            self._lab_city = lab_city
            self.lab.set_network(engine.network)
        self.selected_incident = None
        self.centre.map.selected_incident = None
        c = self.controller
        for box, value in (
            (self.city_box, c.city),
            (self.scenario_box, c.scenario_key),
            (self.strategy_box, c.strategy_key),
            (self.speed_box, c.speed),
        ):
            if box.currentData() != value:  # keep the controls in step with the model
                box.blockSignals(True)
                box.setCurrentIndex(box.findData(value))
                box.blockSignals(False)
        net = engine.network
        self.centre.city_label.setText(
            f"{net.name} · {len(net):,} junctions · {net.road_count // 2:,} roads · "
            f"{len(engine.units)} units"
        )
        attribution = getattr(net, "attribution", "")
        self.statusBar().showMessage(
            f"{engine.strategy.name}" + (f"   ·   {attribution}" if attribution else "")
        )
        self._refresh_panels()

    def _on_frame(self) -> None:
        engine = self.controller.engine
        assert engine is not None
        self.centre.map.show_frame(live_frame(engine))
        self.clock.setText(clock_text(engine.network.start_hour, engine.now))
        self._update_undo_buttons()  # a unit may have just been sent to a reported incident
        self._tick_count += 1
        if not self.controller.running or self._tick_count % PANEL_REFRESH_EVERY == 0:
            self._refresh_panels()

    def _refresh_panels(self) -> None:
        engine = self.controller.engine
        assert engine is not None
        self.kpis.refresh(engine)
        self.centre.queue.refresh(engine, self.selected_incident)
        self.centre.units.refresh(engine)
        self.centre.explanation.refresh(engine, self.selected_incident)
        self.centre.feed.refresh(engine)
        self._update_heatmap()

    def _update_heatmap(self) -> None:
        engine = self.controller.engine
        assert engine is not None
        if not self.centre.heat_button.isChecked():
            self.centre.map.set_heatmap(None)
            return
        nodes = engine.network.nodes
        points = [(nodes[i.node].x, nodes[i.node].y) for i in engine.incidents.values()]
        self.centre.map.set_heatmap(density_grid(points, engine.network.bounds()).tolist())

    def _update_undo_buttons(self) -> None:
        """Name the action Undo/Redo would reverse; turn Undo off, with the reason, if it can't.

        A reported incident gets a unit at once when one is free, and a sent unit is not
        called back, so Undo is often unavailable for incidents: the tooltip says why.
        """
        stack = self.controller.undo_stack
        allowed, text = self.controller.undo_status()
        self.undo_button.setEnabled(allowed)
        if allowed:
            self.undo_button.setToolTip(f"Undo: {text} (Ctrl+Z)")
        elif text:
            self.undo_button.setToolTip(text)
        else:
            self.undo_button.setToolTip(UNDO_TIP)
        self.redo_button.setEnabled(stack.canRedo())
        self.redo_button.setToolTip(
            f"Redo: {stack.redoText()} (Ctrl+Y)" if stack.canRedo() else "Redo (Ctrl+Y)"
        )

    def _on_run_state(self, running: bool) -> None:
        self.play_button.setText("Pause" if running else "Start")
        color = theme.STATUS["available"] if running else theme.MUTED
        text = "SIMULATION ACTIVE" if running else "PAUSED"
        self.status_pill.setText(f"● {text}")
        self.status_pill.setStyleSheet(
            f"color: {color}; border: 1px solid {color}; border-radius: 10px;"
            " padding: 2px 10px; font-size: 8.5pt; font-weight: 600; background: transparent;"
        )

    def _on_message(self, level: str, text: str) -> None:
        if level == "error":
            QMessageBox.warning(self, "NEXUS", text)
        else:
            self.statusBar().showMessage(text, 8000)

    def _select_incident(self, incident_id: str) -> None:
        self.selected_incident = incident_id
        self.centre.map.selected_incident = incident_id
        self._on_frame()
        self._refresh_panels()

    def _report_incident_at(self, node: int) -> None:
        engine = self.controller.engine
        assert engine is not None
        dialog = IncidentDialog(engine.network.sector_of(node), self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            # Qt returns a StrEnum stored as item data as a plain str, so rebuild the enums.
            kind = IncidentType(dialog.kind.currentData())
            severity = Severity(dialog.severity.currentData())
            self.controller.add_incident(node, kind, severity)

    def closeEvent(self, event):  # noqa: N802
        """Stop the simulation, the Lab animation and any benchmark thread (GUI-12)."""
        self.controller.pause()
        self.lab.shutdown()
        self.replay.pause()
        self.analytics.shutdown()
        super().closeEvent(event)
