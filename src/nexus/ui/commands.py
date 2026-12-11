"""Undoable user actions (Command pattern, on Qt's QUndoStack).

Each user action is an object with ``redo`` (do it) and ``undo`` (reverse it).
QUndoStack keeps the history, so Undo/Redo buttons work for every action and
a new action automatically discards the redo history (CMD-05).
"""

from __future__ import annotations

from PySide6.QtGui import QUndoCommand

from nexus.domain.models import IncidentType, RequestStatus, Severity
from nexus.simulation.engine import SimulationEngine


class UndoableCommand(QUndoCommand):
    """Base class: adds ``can_undo`` so the UI can refuse an impossible undo."""

    def can_undo(self) -> tuple[bool, str]:
        """Return ``(allowed, reason_if_not)``."""
        return True, ""


class ToggleRoadCommand(UndoableCommand):
    """Close an open road, or reopen a closed one."""

    def __init__(self, engine: SimulationEngine, u: int, v: int) -> None:
        self.engine, self.u, self.v = engine, u, v
        net = engine.network
        self.closing = net.is_open(u, v) or net.is_open(v, u)
        super().__init__(f"{'Close' if self.closing else 'Reopen'} road {u}-{v}")

    def redo(self) -> None:  # noqa: D102
        if self.closing:
            self.engine.close_road(self.u, self.v)
        else:
            self.engine.reopen_road(self.u, self.v)

    def undo(self) -> None:  # noqa: D102
        if self.closing:
            self.engine.reopen_road(self.u, self.v)
        else:
            self.engine.close_road(self.u, self.v)


class AddIncidentCommand(UndoableCommand):
    """Report an incident at a junction; undo withdraws it if no unit was sent yet."""

    def __init__(
        self, engine: SimulationEngine, node: int, kind: IncidentType, severity: Severity
    ) -> None:
        super().__init__(f"Add {severity.label.lower()} {kind.value} incident")
        self.engine, self.node, self.kind, self.severity = engine, node, kind, severity
        self.incident_id: str | None = None

    def redo(self) -> None:  # noqa: D102
        incident = self.engine.add_incident(self.node, self.kind, self.severity, note="manual")
        self.incident_id = incident.id
        self.setText(f"Add {incident.id} ({self.severity.label} {incident.title.lower()})")

    def undo(self) -> None:  # noqa: D102
        if self.incident_id is not None:
            self.engine.withdraw_incident(self.incident_id)

    def can_undo(self) -> tuple[bool, str]:  # noqa: D102
        incident = self.engine.incidents.get(self.incident_id or "")
        if incident is None:
            return True, ""
        if any(r.status is not RequestStatus.QUEUED for r in incident.requests):
            return False, (
                f"{incident.id} cannot be undone: units have already been dispatched to it."
            )
        return True, ""
