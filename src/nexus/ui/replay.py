"""Replay tab: scrub through the current run, or a saved one, with a time slider.

The map is rebuilt for any time ``t`` by ``replay_frame``: for each unit a
binary search finds the latest journey started by ``t`` and the unit is placed
along it. Decisions up to ``t`` are found with ``upper_bound`` on their times.
Nothing is re-simulated, so moving the slider backwards is as fast as forwards.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QSlider,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from nexus.algorithms.search import upper_bound
from nexus.domain.network import RoadNetwork
from nexus.errors import NexusError
from nexus.persistence.repository import Repository, SavedRun
from nexus.simulation.engine import SimulationEngine, Trip
from nexus.simulation.frames import ReplayIncident, replay_frame
from nexus.simulation.scenarios import build_scenario
from nexus.ui.lab import section
from nexus.ui.map_view import CityMapView
from nexus.ui.panels.command_panels import clock_text

CURRENT = -1
REPLAY_SPEED_S = 20.0  # simulated seconds per 50 ms tick while playing (x400)


@dataclass
class ReplayData:
    """Everything the replay needs, from either a live engine or the database."""

    title: str
    network: RoadNetwork
    duration_s: float
    unit_types: dict[str, str]
    home_nodes: dict[str, int]
    trips_by_unit: dict[str, list[Trip]]
    incidents: list[ReplayIncident]
    decisions: list[tuple[float, str, str | None, str]] = field(default_factory=list)


def from_engine(engine: SimulationEngine, title: str) -> ReplayData:
    """Replay data for a run still in memory."""
    trips: dict[str, list[Trip]] = {}
    for trip in engine.trips:
        trips.setdefault(trip.unit_id, []).append(trip)
    return ReplayData(
        title,
        engine.network,
        engine.now,
        {u.id: u.type.value for u in engine.units.values()},
        {u.id: u.home_node for u in engine.units.values()},
        trips,
        [
            ReplayIncident(i.id, int(i.severity), i.title, i.node, i.reported_at, i.resolved_at)
            for i in sorted(engine.incidents.values(), key=lambda i: i.reported_at)
        ],
        [(d.time_s, d.incident_id, d.unit_id, d.reason) for d in engine.decisions],
    )


def from_saved(run: SavedRun) -> ReplayData:
    """Replay data for a run loaded from the database (the city is rebuilt from its seed)."""
    network = build_scenario(run.scenario, run.city, run.seed).network
    return ReplayData(
        f"Saved run #{run.id} · {run.scenario} · {run.strategy.upper()}",
        network,
        run.sim_time_s,
        run.unit_types,
        run.home_nodes,
        run.trips_by_unit,
        run.incidents,
        run.decisions,
    )


class ReplayTab(QWidget):
    """The Replay tab."""

    message = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self.data: ReplayData | None = None
        self.engine: SimulationEngine | None = None
        self.repository: Repository | None = None
        self._decision_times: list[float] = []
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        frame, body = section("Replay")
        row = QHBoxLayout()
        self.source_box = QComboBox()
        self.source_box.setMinimumWidth(320)
        self.refresh_button = QPushButton("Refresh list")
        self.load_button = QPushButton("Load")
        self.load_button.setObjectName("Primary")
        row.addWidget(QLabel("Run"))
        row.addWidget(self.source_box)
        row.addWidget(self.refresh_button)
        row.addWidget(self.load_button)
        row.addStretch(1)
        self.title = QLabel("")
        self.title.setObjectName("Muted")
        row.addWidget(self.title)
        body.addLayout(row)
        self.map = CityMapView()
        body.addWidget(self.map, 1)
        scrub = QHBoxLayout()
        self.play_button = QPushButton("Play")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.time_label = QLabel("--:--:--")
        self.time_label.setObjectName("Clock")
        scrub.addWidget(self.play_button)
        scrub.addWidget(self.slider, 1)
        scrub.addWidget(self.time_label)
        body.addLayout(scrub)
        splitter.addWidget(frame)

        side, side_body = section("Decisions up to this moment")
        self.decision_list = QListWidget()
        self.decision_list.setWordWrap(True)
        side_body.addWidget(self.decision_list)
        splitter.addWidget(side)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.addWidget(splitter)

        self.refresh_button.clicked.connect(self.refresh_sources)
        self.load_button.clicked.connect(self.load_selected)
        self.slider.valueChanged.connect(self.show_time)
        self.play_button.clicked.connect(self.toggle_play)

    # -------------------------------------------------------------- sources
    def set_engine(self, engine: SimulationEngine) -> None:
        """Remember the live engine, so 'Current run' can be replayed."""
        self.engine = engine
        if self.source_box.count() == 0:
            self.refresh_sources()

    def refresh_sources(self) -> None:
        """List the current run and every saved run."""
        self.source_box.clear()
        self.source_box.addItem("Current run (so far)", CURRENT)
        if self.repository is not None:
            for run in self.repository.list_runs():
                text = (
                    f"#{run.id}  {run.created_at[:16].replace('T', ' ')}  {run.city} · "
                    f"{run.scenario} · {run.strategy.upper()} · {run.incidents} incidents"
                )
                self.source_box.addItem(text, run.id)

    def load_selected(self) -> None:
        """Load the run chosen in the list and show its first moment."""
        key = self.source_box.currentData()
        try:
            if key in (None, CURRENT):
                if self.engine is None:
                    return
                self.load(from_engine(self.engine, "Current run"))
            else:
                assert self.repository is not None
                self.load(from_saved(self.repository.load_run(int(key))))
        except NexusError as exc:
            self.message.emit("error", exc.user_message)

    def load(self, data: ReplayData) -> None:
        """Show ``data`` from time 0."""
        self.pause()
        self.data = data
        self._decision_times = [d[0] for d in data.decisions]
        if self.map.network is not data.network:
            self.map.set_network(data.network)
        self.title.setText(data.title)
        self.slider.blockSignals(True)
        self.slider.setRange(0, int(data.duration_s))
        self.slider.setValue(0)
        self.slider.blockSignals(False)
        self.show_time(0)

    # -------------------------------------------------------------- scrubbing
    def show_time(self, t: int) -> None:
        """Rebuild the map and the decision list for simulated second ``t``."""
        data = self.data
        if data is None:
            return
        frame = replay_frame(
            data.network, t, data.unit_types, data.home_nodes, data.trips_by_unit, data.incidents
        )
        self.map.show_frame(frame)
        self.time_label.setText(clock_text(data.network.start_hour, t))
        shown = upper_bound(self._decision_times, float(t))  # decisions made by time t
        self.decision_list.clear()
        for time_s, incident, unit, reason in reversed(data.decisions[max(0, shown - 40) : shown]):
            stamp = clock_text(data.network.start_hour, time_s)
            who = unit or "waiting"
            self.decision_list.addItem(f"{stamp}  {incident} → {who}\n{reason}")

    def toggle_play(self) -> None:
        """Play or pause the replay."""
        if self._timer.isActive():
            self.pause()
        elif self.data is not None:
            if self.slider.value() >= self.slider.maximum():
                self.slider.setValue(0)
            self._timer.start()
            self.play_button.setText("Pause")

    def pause(self) -> None:
        """Stop playing."""
        self._timer.stop()
        self.play_button.setText("Play")

    def _tick(self) -> None:
        value = self.slider.value() + int(REPLAY_SPEED_S)
        if value >= self.slider.maximum():
            value = self.slider.maximum()
            self.pause()
        self.slider.setValue(value)
