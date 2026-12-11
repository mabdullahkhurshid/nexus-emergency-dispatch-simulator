"""Interactive city map (Qt Graphics View).

Static layers (sector grid, roads, stations) are drawn once per city as a few
large paths, which keeps even the Lahore network (thousands of roads) smooth.
Dynamic layers (units, routes, incidents, closures) are refreshed from a
``Frame`` on every timer tick. Markers ignore zoom so they stay readable.

User input is turned into Qt *signals* - ``roadClicked``, ``nodeClicked``,
``incidentClicked`` - so the map never changes the simulation itself
(event-driven design: the controller decides what a click means).
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsPolygonItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QGridLayout,
    QLabel,
)

from nexus.domain.network import RoadNetwork
from nexus.simulation.frames import Frame
from nexus.ui import theme

MODE_SELECT, MODE_ROAD, MODE_INCIDENT = "select", "road", "incident"
CLICK_TOLERANCE_PX = 8.0


def _pen(color: str, width: float, style: Qt.PenStyle = Qt.PenStyle.SolidLine) -> QPen:
    pen = QPen(QColor(color), width, style)
    pen.setCosmetic(True)  # width in screen pixels, whatever the zoom
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _segment_distance(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    """Distance from point P to segment AB."""
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


class UnitItem(QGraphicsEllipseItem):
    """A unit marker: filled with its type colour, outlined by its status."""

    RADIUS = 6.5

    def __init__(self, unit_id: str, unit_type: str) -> None:
        r = self.RADIUS
        super().__init__(-r, -r, 2 * r, 2 * r)
        self.unit_id = unit_id
        self.setBrush(QBrush(QColor(theme.UNIT[unit_type])))
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.setZValue(30)
        self._status = ""

    @property
    def status(self) -> str:
        """The status currently shown."""
        return self._status

    def set_status(self, status: str) -> None:
        """Show the unit status as outline colour, width and opacity."""
        if status == self._status:
            return
        self._status = status
        width = 2.5 if status in ("en_route", "on_scene") else 1.2
        color = theme.STATUS[status] if status != "available" else "#0B0F14"
        self.setPen(_pen(color, width))
        self.setOpacity(0.55 if status == "returning" else 1.0)
        self.setToolTip(f"{self.unit_id} - {theme.STATUS_NAME[status]}")


class IncidentItem(QGraphicsPolygonItem):
    """An incident marker: a diamond in its severity colour."""

    SIZE = 8.0

    def __init__(self, incident_id: str) -> None:
        s = self.SIZE
        diamond = QPolygonF([QPointF(0, -s), QPointF(s, 0), QPointF(0, s), QPointF(-s, 0)])
        super().__init__(diamond)
        self.incident_id = incident_id
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.setZValue(35)  # above units, so an incident with a unit on scene stays visible
        self._key: tuple[int, bool] | None = None

    def set_look(self, severity: int, title: str, selected: bool) -> None:
        """Colour the marker by severity; outline it in white when selected."""
        key = (severity, selected)
        if key == self._key:
            return
        self._key = key
        self.setBrush(QBrush(QColor(theme.SEVERITY[severity])))
        self.setPen(_pen("#FFFFFF" if selected else "#0B0F14", 2.4 if selected else 1.2))
        self.setToolTip(f"{self.incident_id} - {title} ({theme.SEVERITY_NAME[severity]})")


class PointsItem(QGraphicsItem):
    """Many dots drawn in one paint call, at a fixed size in screen pixels.

    Used by the Algorithm Lab to show thousands of explored junctions without
    creating thousands of scene items.
    """

    def __init__(
        self,
        points: list[QPointF],
        color: str,
        size: float,
        rect: QRectF,
        ring: str | None = None,
    ) -> None:
        super().__init__()
        self._points = points
        self._ring = QPen(QColor(ring), 2.0) if ring else None
        self._color = QColor(color)
        self._size = size
        self._rect = rect

    def boundingRect(self) -> QRectF:  # noqa: N802 (Qt naming)
        """Cover the whole city (the dots can be anywhere in it)."""
        return self._rect

    def paint(self, painter, _option, _widget=None):  # type: ignore[no-untyped-def]
        """Map each point to the screen, then draw a dot of fixed pixel size there."""
        transform = painter.worldTransform()
        painter.save()
        painter.resetTransform()
        painter.setPen(self._ring if self._ring is not None else Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(self._color))
        r = self._size / 2
        for point in self._points:
            p = transform.map(point)
            painter.drawEllipse(QRectF(p.x() - r, p.y() - r, self._size, self._size))
        painter.restore()


class Legend(QFrame):
    """Small key in the corner of the map."""

    def __init__(self, parent: QGraphicsView) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self.setStyleSheet(
            f"QFrame#Panel {{ background: rgba(21,27,34,225); border: 1px solid {theme.BORDER};"
            " border-radius: 6px; }} QLabel { background: transparent; font-size: 8.5pt; }"
        )
        grid = QGridLayout(self)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(3)
        rows = [
            ("●", theme.UNIT["ambulance"], "Ambulance"),
            ("●", theme.UNIT["fire_engine"], "Fire engine"),
            ("●", theme.UNIT["police"], "Police"),
            ("◆", theme.SEVERITY[1], "Critical"),
            ("◆", theme.SEVERITY[2], "High"),
            ("◆", theme.SEVERITY[3], "Moderate"),
            ("◆", theme.SEVERITY[4], "Low"),
            ("━", theme.ROUTE, "Response route"),
            ("╍", theme.CLOSED, "Road closed"),
        ]
        for i, (glyph, color, text) in enumerate(rows):
            g = QLabel(glyph)
            g.setStyleSheet(f"color: {color}; font-size: 10pt;")
            grid.addWidget(g, i, 0)
            grid.addWidget(QLabel(text), i, 1)
        self.adjustSize()


class CityMapView(QGraphicsView):
    """The live city map."""

    roadClicked = Signal(int, int)
    nodeClicked = Signal(int)
    incidentClicked = Signal(str)

    def __init__(self, parent: object | None = None, *, show_legend: bool = True) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QColor(theme.MAP_BG))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.BoundingRectViewportUpdate)
        self.network: RoadNetwork | None = None
        self.mode = MODE_SELECT
        self.selected_incident: str | None = None
        self._units: dict[str, UnitItem] = {}
        self._routes: dict[str, QGraphicsPathItem] = {}
        self._incidents: dict[str, IncidentItem] = {}
        self._closed_item: QGraphicsPathItem | None = None
        self._closed_key: frozenset[tuple[int, int]] | None = None
        self._heat_item: QGraphicsPixmapItem | None = None
        self._undirected: list[tuple[int, int]] = []
        self._overlays: dict[str, QGraphicsItem] = {}
        self._auto_fit = True  # keep fitting on resize until the user zooms or pans
        self.legend = Legend(self) if show_legend else None
        self.set_mode(MODE_SELECT)

    # -------------------------------------------------------------- static layers
    def set_network(self, network: RoadNetwork) -> None:
        """Draw a new city and fit it in the view."""
        scene = self.scene()
        scene.clear()
        self._units.clear()
        self._routes.clear()
        self._incidents.clear()
        self._closed_item = None
        self._closed_key = None
        self._heat_item = None
        self._overlays.clear()
        self.network = network

        min_x, min_y, max_x, max_y = network.bounds()
        pad = 0.04 * max(max_x - min_x, max_y - min_y)
        rect = QRectF(
            min_x - pad, -max_y - pad, (max_x - min_x) + 2 * pad, (max_y - min_y) + 2 * pad
        )
        scene.setSceneRect(rect)
        self._draw_sectors(min_x, min_y, max_x, max_y)

        seen: set[tuple[int, int]] = set()
        paths = {cls: QPainterPath() for cls in theme.ROAD}
        nodes = network.nodes
        for road in network.roads():
            key = (min(road.u, road.v), max(road.u, road.v))
            if key in seen:
                continue
            seen.add(key)
            a, b = nodes[road.u], nodes[road.v]
            path = paths[road.road_class.value]
            path.moveTo(a.x, -a.y)
            path.lineTo(b.x, -b.y)
        self._undirected = sorted(seen)
        for z, cls in enumerate(["local", "collector", "arterial"]):
            item = scene.addPath(paths[cls], _pen(theme.ROAD[cls], theme.ROAD_WIDTH[cls]))
            item.setZValue(2 + z)

        for station in network.stations:
            node = nodes[station.node]
            letter = {"hospital": "H", "fire_station": "F", "police_station": "P"}[
                station.type.value
            ]
            color = theme.UNIT[station.type.unit_type.value]
            box = scene.addRect(-9, -9, 18, 18, _pen(color, 1.6), QBrush(QColor(theme.PANEL)))
            box.setPos(node.x, -node.y)
            box.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
            box.setZValue(20)
            box.setToolTip(station.name)
            label = QGraphicsSimpleTextItem(letter, box)
            label.setFont(QFont(theme.FONT_UI, 8, QFont.Weight.Bold))
            label.setBrush(QBrush(QColor(color)))
            br = label.boundingRect()
            label.setPos(-br.width() / 2, -br.height() / 2)
        self.fit()

    def _draw_sectors(self, min_x: float, min_y: float, max_x: float, max_y: float) -> None:
        assert self.network is not None
        cols, rows = self.network.sectors
        pen = _pen(theme.SECTOR_LINE, 1.0, Qt.PenStyle.DashLine)
        w, h = (max_x - min_x) / cols, (max_y - min_y) / rows
        for c in range(1, cols):
            self.scene().addLine(min_x + c * w, -max_y, min_x + c * w, -min_y, pen).setZValue(1)
        for r in range(1, rows):
            self.scene().addLine(min_x, -max_y + r * h, max_x, -max_y + r * h, pen).setZValue(1)
        font = QFont(theme.FONT_MONO, 8)
        for r in range(rows):
            for c in range(cols):
                text = self.scene().addSimpleText(f"{r * cols + c + 1:02d}", font)
                text.setBrush(QBrush(QColor(theme.SECTOR_LABEL)))
                text.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
                text.setPos(min_x + c * w + w * 0.03, -max_y + r * h + h * 0.03)
                text.setZValue(1)

    def fit(self) -> None:
        """Fit the whole city in the view (and keep it fitted when the window resizes)."""
        self._auto_fit = True
        self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    # -------------------------------------------------------------- dynamic layers
    def show_frame(self, frame: Frame) -> None:
        """Update units, routes, incidents and closures from a frame."""
        scene = self.scene()
        live_units = set()
        for mark in frame.units:
            unit_item = self._units.get(mark.id)
            if unit_item is None:
                unit_item = UnitItem(mark.id, mark.type)
                scene.addItem(unit_item)
                self._units[mark.id] = unit_item
            unit_item.setPos(mark.x, -mark.y)
            unit_item.set_status(mark.status)
            live_units.add(mark.id)
        for unit_id in list(self._units):
            if unit_id not in live_units:
                scene.removeItem(self._units.pop(unit_id))

        for unit_id in list(self._routes):
            if unit_id not in frame.routes:
                scene.removeItem(self._routes.pop(unit_id))
        for unit_id, points in frame.routes.items():
            path = QPainterPath(QPointF(points[0][0], -points[0][1]))
            for x, y in points[1:]:
                path.lineTo(x, -y)
            route_item = self._routes.get(unit_id)
            if route_item is None:
                route_item = scene.addPath(path, _pen(theme.ROUTE, 2.2))
                route_item.setZValue(10)
                self._routes[unit_id] = route_item
            else:
                route_item.setPath(path)
            owner = self._units.get(unit_id)
            route_item.setOpacity(0.35 if owner and owner.status == "returning" else 0.9)

        live_incidents = set()
        for inc in frame.incidents:
            inc_item = self._incidents.get(inc.id)
            if inc_item is None:
                inc_item = IncidentItem(inc.id)
                scene.addItem(inc_item)
                self._incidents[inc.id] = inc_item
            inc_item.setPos(inc.x, -inc.y)
            inc_item.set_look(inc.severity, inc.title, inc.id == self.selected_incident)
            live_incidents.add(inc.id)
        for inc_id in list(self._incidents):
            if inc_id not in live_incidents:
                scene.removeItem(self._incidents.pop(inc_id))

        if frame.closed != self._closed_key:
            self._draw_closed(frame.closed)

    def _draw_closed(self, closed: frozenset[tuple[int, int]]) -> None:
        assert self.network is not None
        self._closed_key = closed
        if self._closed_item is not None:
            self.scene().removeItem(self._closed_item)
            self._closed_item = None
        if not closed:
            return
        path = QPainterPath()
        done: set[tuple[int, int]] = set()
        for u, v in closed:
            key = (min(u, v), max(u, v))
            if key in done:
                continue
            done.add(key)
            a, b = self.network.nodes[u], self.network.nodes[v]
            path.moveTo(a.x, -a.y)
            path.lineTo(b.x, -b.y)
        self._closed_item = self.scene().addPath(
            path, _pen(theme.CLOSED, 3.6, Qt.PenStyle.DashLine)
        )
        self._closed_item.setZValue(8)

    def set_heatmap(self, grid: list[list[float]] | None) -> None:
        """Overlay an incident-density grid (rows north to south), or remove it."""
        if self._heat_item is not None:
            self.scene().removeItem(self._heat_item)
            self._heat_item = None
        if not grid or self.network is None:
            return
        rows, cols = len(grid), len(grid[0])
        peak = max(max(row) for row in grid) or 1.0
        image = QImage(cols, rows, QImage.Format.Format_ARGB32)
        for r in range(rows):
            for c in range(cols):
                v = grid[r][c] / peak
                alpha = int(200 * min(1.0, v) ** 0.7) if v > 0.02 else 0
                image.setPixelColor(c, r, QColor(240, 75 + int(90 * (1 - v)), 60, alpha))
        min_x, min_y, max_x, max_y = self.network.bounds()
        pixmap = QPixmap.fromImage(
            image.scaled(
                cols * 8,
                rows * 8,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        item = self.scene().addPixmap(pixmap)
        item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        item.setTransform(
            QTransform.fromScale(
                (max_x - min_x) / pixmap.width(), (max_y - min_y) / pixmap.height()
            )
        )
        item.setPos(min_x, -max_y)
        item.setZValue(1.5)
        self._heat_item = item

    def set_points(
        self,
        name: str,
        nodes: list[int],
        color: str,
        size: float,
        z: float,
        ring: str | None = None,
    ) -> None:
        """Show junctions as dots in a named overlay layer (replacing that layer)."""
        self.clear_overlay(name)
        if not nodes or self.network is None:
            return
        coords = self.network.nodes
        points = [QPointF(coords[n].x, -coords[n].y) for n in nodes]
        item = PointsItem(points, color, size, self.scene().sceneRect(), ring)
        item.setZValue(z)
        self.scene().addItem(item)
        self._overlays[name] = item

    def set_path(self, name: str, nodes: list[int], color: str, width: float, z: float) -> None:
        """Show a route through the given junctions in a named overlay layer."""
        self.clear_overlay(name)
        if len(nodes) < 2 or self.network is None:
            return
        coords = self.network.nodes
        path = QPainterPath(QPointF(coords[nodes[0]].x, -coords[nodes[0]].y))
        for n in nodes[1:]:
            path.lineTo(coords[n].x, -coords[n].y)
        item = self.scene().addPath(path, _pen(color, width))
        item.setZValue(z)
        self._overlays[name] = item

    def set_closed_roads(self, closed: frozenset[tuple[int, int]]) -> None:
        """Draw closed roads (used by views that have no simulation frame)."""
        self._draw_closed(closed)

    def clear_overlay(self, name: str) -> None:
        """Remove one overlay layer, if shown."""
        item = self._overlays.pop(name, None)
        if item is not None:
            self.scene().removeItem(item)

    # -------------------------------------------------------------- interaction
    def set_mode(self, mode: str) -> None:
        """Choose what a left click does: select, toggle a road, or add an incident."""
        self.mode = mode
        self.setDragMode(
            QGraphicsView.DragMode.ScrollHandDrag
            if mode == MODE_SELECT
            else QGraphicsView.DragMode.NoDrag
        )
        self.viewport().setCursor(
            Qt.CursorShape.CrossCursor if mode != MODE_SELECT else Qt.CursorShape.OpenHandCursor
        )

    def wheelEvent(self, event):  # noqa: N802 (Qt naming)
        """Zoom in or out around the mouse pointer."""
        factor = 1.18 if event.angleDelta().y() > 0 else 1 / 1.18
        self._auto_fit = False
        self.scale(factor, factor)

    def resizeEvent(self, event):  # noqa: N802
        """Keep the city fitted (until the user zooms) and the legend in its corner."""
        super().resizeEvent(event)
        if self._auto_fit and self.network is not None:
            self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        if self.legend is not None:
            self.legend.move(12, self.height() - self.legend.height() - 12)

    def mousePressEvent(self, event):  # noqa: N802
        """Turn a click into a signal according to the current mode."""
        if event.button() != Qt.MouseButton.LeftButton or self.network is None:
            super().mousePressEvent(event)
            return
        scene_pos = self.mapToScene(event.position().toPoint())
        x, y = scene_pos.x(), -scene_pos.y()
        if self.mode == MODE_ROAD:
            road = self.road_at(x, y)
            if road is not None:
                self.roadClicked.emit(*road)
            return
        if self.mode == MODE_INCIDENT:
            self.nodeClicked.emit(self.network.nearest_node(x, y))
            return
        item = self.itemAt(event.position().toPoint())
        if isinstance(item, IncidentItem):
            self.incidentClicked.emit(item.incident_id)
            return
        self._auto_fit = False  # the user is panning
        super().mousePressEvent(event)

    def road_at(self, x: float, y: float) -> tuple[int, int] | None:
        """Return the road nearest a map point, if within a few pixels of it."""
        assert self.network is not None
        tolerance = CLICK_TOLERANCE_PX / max(1e-9, self.transform().m11())
        nodes = self.network.nodes
        best, best_d = None, tolerance
        for u, v in self._undirected:
            a, b = nodes[u], nodes[v]
            d = _segment_distance(x, y, a.x, a.y, b.x, b.y)
            if d < best_d:
                best, best_d = (u, v), d
        return best
