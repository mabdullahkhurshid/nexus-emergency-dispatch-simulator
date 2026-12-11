"""Side panels of the command centre: KPIs, incident queue, units, decisions, feed."""

from __future__ import annotations

import html
import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from nexus.analytics.metrics import live_kpis
from nexus.domain.models import IncidentStatus, RequestStatus
from nexus.simulation.engine import SimulationEngine
from nexus.ui import theme

STATUS_ORDER = {
    IncidentStatus.QUEUED: 0,
    IncidentStatus.DISPATCHED: 1,
    IncidentStatus.ON_SCENE: 2,
    IncidentStatus.UNREACHABLE: 3,
    IncidentStatus.RESOLVED: 4,
}


def clock_text(network_start_hour: float, t: float) -> str:
    """Format simulated time as ``Day 1  08:15:30``."""
    total = network_start_hour * 3600 + t
    day = int(total // 86400) + 1
    rem = total % 86400
    return f"Day {day}  {int(rem // 3600):02d}:{int(rem % 3600 // 60):02d}:{int(rem % 60):02d}"


def mmss(seconds: float) -> str:
    """Format a duration as ``m:ss`` (or ``--`` if unknown)."""
    if seconds is None or math.isnan(seconds):
        return "--"
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def panel(title: str, body: QWidget, extra: QWidget | None = None) -> QFrame:
    """Wrap a widget in a titled panel."""
    frame = QFrame()
    frame.setObjectName("Panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(10, 8, 10, 10)
    layout.setSpacing(6)
    header = QHBoxLayout()
    label = QLabel(title)
    label.setObjectName("PanelTitle")
    header.addWidget(label)
    header.addStretch(1)
    if extra is not None:
        header.addWidget(extra)
    layout.addLayout(header)
    layout.addWidget(body, 1)
    return frame


def setup_table(table: QTableWidget, headers: list[str], *, selectable: bool = True) -> None:
    """Apply the shared look and behaviour to a read-only table."""
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(
        QAbstractItemView.SelectionMode.SingleSelection
        if selectable
        else QAbstractItemView.SelectionMode.NoSelection
    )
    table.setShowGrid(False)
    table.setWordWrap(False)
    table.setTextElideMode(Qt.TextElideMode.ElideNone)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setDefaultSectionSize(24)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setStretchLastSection(True)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


def _cell(text: str, color: str | None = None) -> QTableWidgetItem:
    item = QTableWidgetItem(text)
    if color:
        item.setForeground(QBrush(QColor(color)))
    return item


# ------------------------------------------------------------------ KPI bar


class KpiCard(QFrame):
    """One key figure with a caption."""

    def __init__(self, caption: str) -> None:
        super().__init__()
        self.setObjectName("Panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(0)
        self.value = QLabel("--")
        self.value.setObjectName("KpiValue")
        label = QLabel(caption)
        label.setObjectName("KpiLabel")
        layout.addWidget(self.value)
        layout.addWidget(label)

    def set(self, text: str, color: str = theme.TEXT) -> None:
        """Show a new value in the given colour."""
        self.value.setText(text)
        self.value.setStyleSheet(f"color: {color};")


class KpiBar(QWidget):
    """The five live KPIs (GUI-03)."""

    def __init__(self) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.cards = {
            "active": KpiCard("Active incidents"),
            "available": KpiCard("Available units"),
            "avg_response": KpiCard("Avg. response time"),
            "resolved": KpiCard("Resolved incidents"),
            "critical_p95": KpiCard("Critical response P95"),
        }
        for card in self.cards.values():
            layout.addWidget(card, 1)

    def refresh(self, engine: SimulationEngine) -> dict[str, float]:
        """Update all five cards from the engine and return the values."""
        k = live_kpis(engine)
        active = int(k["active"])
        self.cards["active"].set(f"{active:02d}", theme.SEVERITY[1] if active > 6 else theme.TEXT)
        total = len(engine.units)
        avail = int(k["available"])
        self.cards["available"].set(
            f"{avail:02d}/{total:02d}", theme.SEVERITY[2] if avail <= total // 4 else theme.TEXT
        )
        self.cards["avg_response"].set(
            "--" if math.isnan(k["avg_response"]) else f"{k['avg_response'] / 60:.1f} min"
        )
        self.cards["resolved"].set(f"{int(k['resolved']):02d}")
        self.cards["critical_p95"].set(
            "--" if math.isnan(k["critical_p95"]) else f"{k['critical_p95'] / 60:.1f} min"
        )
        return k


# ------------------------------------------------------------------ incident queue


class IncidentQueuePanel(QTableWidget):
    """Active incidents: queued ones first, in the order they will be served."""

    incidentSelected = Signal(str)
    HEADERS = ["Incident", "Type", "Severity", "Sector", "Status", "Waiting"]

    def __init__(self) -> None:
        super().__init__()
        setup_table(self, self.HEADERS)
        self.itemSelectionChanged.connect(self._on_selection)
        self._ids: list[str] = []
        self._updating = False

    def refresh(self, engine: SimulationEngine, selected: str | None) -> None:
        """Rebuild the table from the engine, keeping the selected incident highlighted."""
        order = {r.incident_id: i for i, r in enumerate(engine.pending_requests())}
        incidents = sorted(
            engine.active_incidents(),
            key=lambda i: (
                STATUS_ORDER[i.status],
                order.get(i.id, 10**6),
                i.severity,
                i.reported_at,
            ),
        )
        self._updating = True
        self.setRowCount(len(incidents))
        self._ids = [i.id for i in incidents]
        for row, inc in enumerate(incidents):
            waiting = (
                engine.now - inc.reported_at
                if inc.first_arrival is None
                else inc.first_arrival - inc.reported_at
            )
            status = {
                IncidentStatus.QUEUED: ("Queued", theme.SEVERITY[2]),
                IncidentStatus.DISPATCHED: ("Dispatched", theme.STATUS["en_route"]),
                IncidentStatus.ON_SCENE: ("On scene", theme.STATUS["available"]),
                IncidentStatus.UNREACHABLE: ("Unreachable", theme.CLOSED),
            }.get(inc.status, (inc.status.value, theme.MUTED))
            cells = [
                _cell(inc.id),
                _cell(inc.title),
                _cell(f"● {inc.severity.label}", theme.SEVERITY[int(inc.severity)]),
                _cell(f"{engine.network.sector_of(inc.node):02d}", theme.MUTED),
                _cell(status[0], status[1]),
                _cell(mmss(waiting), theme.MUTED),
            ]
            for col, cell in enumerate(cells):
                self.setItem(row, col, cell)
        self.resizeColumnsToContents()
        if selected in self._ids:
            self.selectRow(self._ids.index(selected))
        else:
            self.clearSelection()
        self._updating = False

    def _on_selection(self) -> None:
        if self._updating:
            return
        rows = self.selectionModel().selectedRows()
        if rows:
            self.incidentSelected.emit(self._ids[rows[0].row()])


# ------------------------------------------------------------------ units


class UnitPanel(QTableWidget):
    """Status of every unit."""

    HEADERS = ["Unit", "Type", "Status", "Sector", "Assignment"]

    def __init__(self) -> None:
        super().__init__()
        setup_table(self, self.HEADERS, selectable=False)

    def refresh(self, engine: SimulationEngine) -> None:
        """Rebuild the table from the engine."""
        units = sorted(engine.units.values(), key=lambda u: u.id)
        self.setRowCount(len(units))
        for row, unit in enumerate(units):
            node, _ = unit.location_at(engine.now)
            assignment = unit.request_id.split("/")[0] if unit.request_id else ""
            cells = [
                _cell(unit.id, theme.UNIT[unit.type.value]),
                _cell(unit.type.label),
                _cell(theme.STATUS_NAME[unit.status.value], theme.STATUS[unit.status.value]),
                _cell(f"{engine.network.sector_of(node):02d}", theme.MUTED),
                _cell(assignment),
            ]
            for col, cell in enumerate(cells):
                self.setItem(row, col, cell)
        self.resizeColumnsToContents()


# ------------------------------------------------------------------ explanation


class ExplanationPanel(QTextBrowser):
    """Why each unit was (or was not) sent to the selected incident."""

    def __init__(self) -> None:
        super().__init__()
        self.setOpenLinks(False)
        self._last_html = ""

    def refresh(self, engine: SimulationEngine, incident_id: str | None) -> None:
        """Show the decisions for an incident (or the latest decision if none is selected)."""
        if incident_id is None or incident_id not in engine.incidents:
            decisions = engine.decisions[-1:]
            if not decisions:
                self._set(
                    f"<p style='color:{theme.MUTED}'>Select an incident in the queue or on the "
                    "map to see why each unit was chosen.</p>"
                )
                return
            incident_id = decisions[0].incident_id
            if incident_id not in engine.incidents:
                return
        inc = engine.incidents[incident_id]
        sev_color = theme.SEVERITY[int(inc.severity)]
        start = engine.network.start_hour
        parts = [
            f"<p style='margin:0'><b style='font-size:11pt'>Dispatch decision - {inc.id}</b></p>",
            f"<p style='margin:2px 0 8px 0;color:{theme.MUTED}'>{html.escape(inc.title)} · "
            f"<span style='color:{sev_color}'>{inc.severity.label}</span> · sector "
            f"{engine.network.sector_of(inc.node):02d} · reported "
            f"{clock_text(start, inc.reported_at)[-8:]}</p>",
        ]
        for request in inc.requests:
            unit = request.assigned_unit or "-"
            status = {
                RequestStatus.QUEUED: "waiting",
                RequestStatus.ASSIGNED: "en route",
                RequestStatus.ON_SCENE: "on scene",
                RequestStatus.DONE: "complete",
                RequestStatus.UNREACHABLE: "unreachable",
            }[request.status]
            role = "" if request.primary else " (support)"
            parts.append(
                f"<p style='margin:0'>{request.unit_type.label}{role}: <b>{unit}</b> "
                f"<span style='color:{theme.MUTED}'>- {status}</span></p>"
            )
        parts.append(
            f"<p style='margin:10px 0 0 0;color:{theme.MUTED};font-size:8.5pt'>DECISIONS</p>"
        )
        for d in reversed(engine.latest_decision(incident_id)[-6:]):
            eta = f" · ETA {d.eta_s / 60:.1f} min" if d.eta_s is not None else ""
            alt = (
                f"<br><span style='color:{theme.MUTED}'>Alternative: {d.runner_up_id} · "
                f"{d.runner_up_eta_s / 60:.1f} min</span>"
                if d.runner_up_id and d.runner_up_eta_s is not None
                else ""
            )
            parts.append(
                f"<p style='margin:8px 0 0 0'><span style='color:{theme.MUTED}'>"
                f"{clock_text(start, d.time_s)[-8:]}</span> "
                f"<b>{d.unit_id or 'Queued'}</b>{eta}{alt}</p>"
                f"<p style='margin:2px 0 0 0'>{html.escape(d.reason)}</p>"
            )
        parts.append(
            f"<p style='margin-top:10px;color:{theme.MUTED};font-size:8.5pt'>"
            f"Strategy: {html.escape(engine.strategy.name)}</p>"
        )
        self._set("".join(parts))

    def _set(self, text: str) -> None:
        if text != self._last_html:
            self._last_html = text
            self.setHtml(text)


# ------------------------------------------------------------------ activity feed


class ActivityFeed(QListWidget):
    """Most recent events, newest first."""

    KIND_COLOR = {
        "incident": theme.SEVERITY[2],
        "dispatch": theme.STATUS["en_route"],
        "arrived": theme.STATUS["available"],
        "resolved": theme.MUTED,
        "closure": theme.CLOSED,
        "reopen": theme.STATUS["available"],
        "reroute": theme.SEVERITY[3],
        "unreachable": theme.CLOSED,
    }
    MAX_ITEMS = 250

    def __init__(self) -> None:
        super().__init__()
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._shown = 0

    def restart(self) -> None:
        """Empty the feed for a new run.

        Deliberately *not* called ``reset``: that name would override Qt's virtual
        ``QAbstractItemView.reset``, which ``clear()`` calls - endless recursion (D-004).
        """
        self.clear()
        self._shown = 0

    def refresh(self, engine: SimulationEngine) -> None:
        """Append log entries written since the last refresh (newest first)."""
        new = engine.log[self._shown :]
        self._shown = len(engine.log)
        start = engine.network.start_hour
        for entry in new[-self.MAX_ITEMS :]:
            item = QListWidgetItem(f"{clock_text(start, entry.time_s)[-8:]}   {entry.text}")
            item.setForeground(QBrush(QColor(self.KIND_COLOR.get(entry.kind, theme.TEXT))))
            self.insertItem(0, item)
        while self.count() > self.MAX_ITEMS:
            self.takeItem(self.count() - 1)
