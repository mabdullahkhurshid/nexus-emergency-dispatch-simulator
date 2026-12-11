"""Snapshots of the city at one moment, for drawing (live view and replay).

A ``Frame`` holds plain values only (ids, colours keys, coordinates), so the
map widget can draw the live engine and a replayed run with the same code, and
frames can be tested without a GUI.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from nexus.algorithms.search import floor_index
from nexus.domain.models import IncidentStatus, Unit, UnitStatus
from nexus.domain.network import RoadNetwork
from nexus.simulation.engine import SimulationEngine, Trip


@dataclass(frozen=True, slots=True)
class UnitMark:
    """Where a unit is drawn and how."""

    id: str
    type: str
    status: str
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class IncidentMark:
    """Where an incident is drawn and how."""

    id: str
    severity: int
    status: str
    x: float
    y: float
    title: str


@dataclass
class Frame:
    """Everything dynamic on the map at time ``time_s``."""

    time_s: float
    units: list[UnitMark] = field(default_factory=list)
    routes: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    incidents: list[IncidentMark] = field(default_factory=list)
    closed: frozenset[tuple[int, int]] = frozenset()


def interpolate(
    network: RoadNetwork, path: Sequence[int], times: Sequence[float], t: float
) -> tuple[float, float, int]:
    """Return ``(x, y, next_index)`` of a vehicle following ``path`` at time ``t``."""
    nodes = network.nodes
    if not path:
        raise ValueError("empty path")
    if t <= times[0]:
        n = nodes[path[0]]
        return n.x, n.y, 0
    if t >= times[-1]:
        n = nodes[path[-1]]
        return n.x, n.y, len(path)
    i = floor_index(times, t)  # last junction already passed
    a, b = nodes[path[i]], nodes[path[i + 1]]
    span = times[i + 1] - times[i]
    f = 0.0 if span <= 0 else (t - times[i]) / span
    return a.x + (b.x - a.x) * f, a.y + (b.y - a.y) * f, i + 1


def _remaining_route(
    network: RoadNetwork, path: Sequence[int], times: Sequence[float], t: float
) -> list[tuple[float, float]]:
    x, y, nxt = interpolate(network, path, times, t)
    return [(x, y)] + [(network.nodes[n].x, network.nodes[n].y) for n in path[nxt:]]


def _unit_mark(
    network: RoadNetwork, unit: Unit, t: float
) -> tuple[UnitMark, list[tuple[float, float]]]:
    if unit.route and t < unit.route_times[-1]:
        x, y, _ = interpolate(network, unit.route, unit.route_times, t)
        route = _remaining_route(network, unit.route, unit.route_times, t)
    else:
        node = network.nodes[unit.route[-1] if unit.route else unit.current_node]
        x, y, route = node.x, node.y, []
    return UnitMark(unit.id, unit.type.value, unit.status.value, x, y), route


def live_frame(engine: SimulationEngine) -> Frame:
    """Build the frame for the engine's current time."""
    t = engine.now
    frame = Frame(t, closed=engine.network.closed_roads)
    for unit in sorted(engine.units.values(), key=lambda u: u.id):
        mark, route = _unit_mark(engine.network, unit, t)
        frame.units.append(mark)
        if route and unit.status in (UnitStatus.EN_ROUTE, UnitStatus.RETURNING):
            frame.routes[unit.id] = route
    for incident in engine.incidents.values():
        if incident.status in (IncidentStatus.RESOLVED,):
            continue
        node = engine.network.nodes[incident.node]
        frame.incidents.append(
            IncidentMark(
                incident.id,
                int(incident.severity),
                incident.status.value,
                node.x,
                node.y,
                incident.title,
            )
        )
    return frame


# ------------------------------------------------------------------ replay


@dataclass(frozen=True, slots=True)
class ReplayIncident:
    """Recorded incident timeline."""

    id: str
    severity: int
    title: str
    node: int
    reported_s: float
    resolved_s: float | None


def replay_frame(
    network: RoadNetwork,
    t: float,
    unit_types: dict[str, str],
    home_nodes: dict[str, int],
    trips_by_unit: dict[str, list[Trip]],
    incidents: Iterable[ReplayIncident],
) -> Frame:
    """Rebuild the map at time ``t`` from recorded trips (binary search per unit)."""
    frame = Frame(t)
    for unit_id in sorted(unit_types):
        trips = trips_by_unit.get(unit_id, [])
        starts = [trip.start_s for trip in trips]
        k = floor_index(starts, t)  # latest trip that has started by time t
        if k < 0:
            node = network.nodes[home_nodes[unit_id]]
            frame.units.append(UnitMark(unit_id, unit_types[unit_id], "available", node.x, node.y))
            continue
        trip = trips[k]
        x, y, _ = interpolate(network, trip.path, trip.times, t)
        moving = t < trip.times[-1]
        status = (
            ("en_route" if trip.purpose == "incident" else "returning")
            if moving
            else ("on_scene" if trip.purpose == "incident" else "available")
        )
        frame.units.append(UnitMark(unit_id, unit_types[unit_id], status, x, y))
        if moving:
            frame.routes[unit_id] = _remaining_route(network, trip.path, trip.times, t)
    for inc in incidents:
        if inc.reported_s <= t and (inc.resolved_s is None or t < inc.resolved_s):
            node = network.nodes[inc.node]
            frame.incidents.append(
                IncidentMark(inc.id, inc.severity, "active", node.x, node.y, inc.title)
            )
    return frame
