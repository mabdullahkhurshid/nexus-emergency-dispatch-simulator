"""Application controller: owns the engine, the clock timer and the undo stack.

The controller is the bridge between the event-driven GUI and the headless
engine. A ``QTimer`` fires every 50 ms; each tick advances simulated time by
``0.05 s x speed`` and emits ``frameReady`` so the views redraw. Widgets never
touch the engine directly - they call controller methods (commands) and
listen to its signals.
"""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QUndoStack

from nexus import config
from nexus.dispatch.strategies import STRATEGIES, make_strategy
from nexus.domain.models import IncidentType, Severity
from nexus.errors import NexusError, ScenarioError, ValidationError
from nexus.simulation.engine import SimulationEngine
from nexus.simulation.scenarios import SCENARIOS, ScenarioRun, build_scenario
from nexus.ui.commands import AddIncidentCommand, ToggleRoadCommand, UndoableCommand

log = logging.getLogger(__name__)
TICK_MS = 50


class SimulationController(QObject):
    """Runs the live simulation shown in the command centre."""

    frameReady = Signal()
    engineReset = Signal(bool)  # True if the city (network) changed
    runStateChanged = Signal(bool)
    message = Signal(str, str)  # (level, text): level is "info" or "error"
    runFinished = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self._tick)
        self.undo_stack = QUndoStack(self)
        self.speed = 16
        self.scenario_key = "standard"
        self.city = "synthetic"
        self.strategy_key = "v5"
        self.seed = 2026
        self.run: ScenarioRun | None = None
        self.engine: SimulationEngine | None = None
        self._finished_reported = False
        self.build(city_changed=True)

    # -------------------------------------------------------------- building
    def build(self, *, city_changed: bool = False) -> None:
        """(Re)create the scenario and engine from the current settings."""
        self.pause()
        try:
            self.run = build_scenario(self.scenario_key, self.city, self.seed)
        except ScenarioError as exc:
            log.warning("Falling back to synthetic city: %s", exc)
            self.message.emit("error", exc.user_message)
            self.city = "synthetic"
            self.run = build_scenario(self.scenario_key, self.city, self.seed)
            city_changed = True
        self.engine = self.run.engine(make_strategy(self.strategy_key))
        self.undo_stack.clear()
        self._finished_reported = False
        log.info("Built %s on %s with %s", self.scenario_key, self.city, self.strategy_key)
        self.engineReset.emit(city_changed)
        self.frameReady.emit()

    def set_scenario(self, key: str) -> None:
        """Switch scenario (rebuilds the city if the scenario uses a different size)."""
        if key not in SCENARIOS:
            raise ValidationError(f"Unknown scenario {key}")
        old_size = SCENARIOS[self.scenario_key].grid_size
        self.scenario_key = key
        self.build(city_changed=SCENARIOS[key].grid_size != old_size or self.city != "synthetic")

    def set_city(self, city: str) -> None:
        """Switch between the synthetic city and Lahore."""
        self.city = city
        self.build(city_changed=True)

    def set_strategy(self, key: str) -> None:
        """Switch dispatch strategy (restarts the scenario so runs stay comparable)."""
        if key not in STRATEGIES:
            raise ValidationError(f"Unknown strategy {key}")
        self.strategy_key = key
        self.build()

    def set_speed(self, speed: int) -> None:
        """Set how many simulated seconds pass per real second (VAL-01)."""
        if speed not in config.SIM_SPEED_CHOICES:
            raise ValidationError(
                f"Speed {speed} not allowed",
                user_message=f"Speed must be one of {config.SIM_SPEED_CHOICES}.",
            )
        self.speed = speed

    # -------------------------------------------------------------- running
    @property
    def running(self) -> bool:
        """True while the clock is advancing."""
        return self.timer.isActive()

    def play(self) -> None:
        """Start the clock."""
        if not self.running:
            self.timer.start()
            self.runStateChanged.emit(True)

    def pause(self) -> None:
        """Stop the clock."""
        if self.timer.isActive():
            self.timer.stop()
            self.runStateChanged.emit(False)

    def toggle(self) -> None:
        """Play if paused, pause if playing."""
        self.pause() if self.running else self.play()

    def reset(self) -> None:
        """Restart the current scenario from time zero."""
        self.build()

    def advance(self, seconds: float) -> None:
        """Advance simulated time (also used by tests without the timer)."""
        assert self.engine is not None
        self.engine.step(seconds)
        self.frameReady.emit()
        if self.engine.finished and not self._finished_reported:
            self._finished_reported = True
            self.pause()
            self.message.emit("info", "Scenario complete - every incident has been resolved.")
            self.runFinished.emit()

    def _tick(self) -> None:
        try:
            self.advance(TICK_MS / 1000.0 * self.speed)
        except Exception:
            self.pause()
            raise

    # -------------------------------------------------------------- commands
    def toggle_road(self, u: int, v: int) -> None:
        """Close or reopen a road (undoable)."""
        assert self.engine is not None
        self._push(ToggleRoadCommand(self.engine, u, v))

    def add_incident(self, node: int, kind: IncidentType, severity: Severity) -> None:
        """Report a manual incident (undoable while no unit has been sent)."""
        assert self.engine is not None
        self._push(AddIncidentCommand(self.engine, node, kind, severity))

    def undo_status(self) -> tuple[bool, str]:
        """Return ``(allowed, text)``: what Undo would reverse, or why it can't (CMD-04)."""
        index = self.undo_stack.index()
        if index == 0:
            return False, ""
        command = self.undo_stack.command(index - 1)
        if isinstance(command, UndoableCommand):
            allowed, reason = command.can_undo()
            if not allowed:
                return False, reason
        return True, self.undo_stack.undoText()

    def undo(self) -> None:
        """Undo the last action, unless it can no longer be reversed (CMD-04)."""
        if self.undo_stack.index() == 0:
            return
        allowed, reason = self.undo_status()
        if not allowed:
            self.message.emit("error", reason)
            return
        self.undo_stack.undo()
        self.frameReady.emit()

    def redo(self) -> None:
        """Redo the last undone action."""
        self.undo_stack.redo()
        self.frameReady.emit()

    def _push(self, command: UndoableCommand) -> None:
        try:
            self.undo_stack.push(command)
        except NexusError as exc:
            self.message.emit("error", exc.user_message)
        self.frameReady.emit()
