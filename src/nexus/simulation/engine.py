"""The discrete-event simulation engine (event-driven paradigm, no GUI code).

The engine owns the clock, the event queue, the units and the incidents. It
advances by repeatedly taking the earliest event, applying it, and - once every
event at that instant has been handled - running one dispatch round if
anything changed. Running dispatch once per instant (not once per event) is
what lets simultaneous emergencies be planned *together* (scenario SCN-02).

The GUI never changes state directly: it calls the command methods
(``close_road``, ``add_incident`` ...) and observes progress through
``listeners`` - the Observer pattern - so the engine stays testable headless.
"""

from __future__ import annotations

import logging
import random
import time as _time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import pairwise

from nexus.algorithms import routing
from nexus.algorithms.search import lower_bound
from nexus.dispatch import explain, preposition
from nexus.dispatch.strategies import Assignment, DispatchContext, DispatchStats, DispatchStrategy
from nexus.domain.models import (
    Decision,
    Incident,
    IncidentStatus,
    IncidentType,
    Request,
    RequestStatus,
    Severity,
    Unit,
    UnitStatus,
)
from nexus.domain.network import RoadNetwork
from nexus.errors import CommandError, UnknownNodeError
from nexus.simulation.events import Event, EventKind, EventQueue
from nexus.simulation.generator import IncidentSpec, make_incident

log = logging.getLogger(__name__)

MAX_EVENTS_PER_RUN = 5_000_000  # guard against an accidental infinite loop


@dataclass(frozen=True, slots=True)
class LogEntry:
    """A line of the activity feed (also stored for replay)."""

    time_s: float
    kind: str
    text: str
    ref: str = ""


@dataclass(frozen=True, slots=True)
class Trip:
    """A recorded journey, used to replay unit movements."""

    unit_id: str
    start_s: float
    path: tuple[int, ...]
    times: tuple[float, ...]
    purpose: str  # "incident", "return" or "reposition"
    request_id: str | None


@dataclass(frozen=True, slots=True)
class ScheduledClosure:
    """A road that closes at ``close_s`` and (optionally) reopens at ``reopen_s``."""

    close_s: float
    u: int
    v: int
    reopen_s: float | None = None


Listener = Callable[[LogEntry], None]


class SimulationEngine:
    """Runs one simulation of a city, a set of units, incidents and a strategy."""

    def __init__(
        self,
        network: RoadNetwork,
        strategy: DispatchStrategy,
        units: Sequence[Unit],
        incidents: Sequence[Incident] = (),
        closures: Sequence[ScheduledClosure] = (),
        *,
        seed: int = 0,
    ) -> None:
        self.network = network
        self.strategy = strategy
        self.now = 0.0
        self.units: dict[str, Unit] = {u.id: u for u in units}
        self.incidents: dict[str, Incident] = {}  # reported so far
        self.requests: dict[str, Request] = {}
        self.queue = strategy.make_queue()
        self.decisions: list[Decision] = []
        self.log: list[LogEntry] = []
        self.trips: list[Trip] = []
        self.stats = DispatchStats()
        self.listeners: list[Listener] = []
        self.events_processed = 0
        self.dispatch_needed = False

        self._events = EventQueue()
        self._future: dict[str, Incident] = {}
        self._busy_since: dict[str, float] = {}
        self._explained_waiting: set[str] = set()
        self._reach_cache: dict[int, set[int]] = {}
        self._standby_allowed: tuple[int, set[int]] | None = None  # (network version, nodes)
        self._next_manual = len(incidents) + 1
        self._seed = seed

        for incident in incidents:
            self._future[incident.id] = incident
            self._events.schedule(
                Event(incident.reported_at, EventKind.INCIDENT_REPORTED, incident.id)
            )
        for closure in closures:
            self._events.schedule(
                Event(closure.close_s, EventKind.ROAD_CLOSED, road=(closure.u, closure.v))
            )
            if closure.reopen_s is not None:
                self._events.schedule(
                    Event(closure.reopen_s, EventKind.ROAD_REOPENED, road=(closure.u, closure.v))
                )
        if strategy.reposition_interval_s:
            self._events.schedule(Event(strategy.reposition_interval_s, EventKind.REPOSITION))
        log.info(
            "Engine created: %d units, %d incidents, strategy %s",
            len(self.units),
            len(incidents),
            strategy.key,
        )

    # ================================================================ running
    def run_until(self, t_end: float) -> None:
        """Process every event up to and including ``t_end`` and set the clock to it."""
        while True:
            next_time = self._events.peek_time()
            if next_time is None or next_time > t_end:
                break
            self.now = max(self.now, next_time)
            # handle *all* events at this instant before dispatching (SIM-02, SCN-02)
            while self._events.peek_time() == next_time:
                self._handle(self._events.pop())
                self.events_processed += 1
                if self.events_processed > MAX_EVENTS_PER_RUN:
                    raise RuntimeError("Event limit exceeded - possible scheduling loop")
            if self.dispatch_needed:
                self._dispatch()
        self.now = max(self.now, t_end)

    def step(self, dt: float) -> None:
        """Advance the clock by ``dt`` simulated seconds."""
        self.run_until(self.now + dt)

    def run_to_completion(self, limit_s: float = 30 * 24 * 3600.0) -> None:
        """Run until no events remain (or the time limit is reached)."""
        while True:
            next_time = self._events.peek_time()
            if next_time is None or next_time > limit_s:
                return
            self.run_until(next_time)

    @property
    def pending_event_count(self) -> int:
        """Number of events still scheduled."""
        return len(self._events)

    @property
    def next_event_time(self) -> float | None:
        """Time of the next scheduled event."""
        return self._events.peek_time()

    # ================================================================ commands
    def close_road(self, u: int, v: int) -> None:
        """Close a road now (user command)."""
        self._handle(Event(self.now, EventKind.ROAD_CLOSED, road=(u, v)))
        if self.dispatch_needed:
            self._dispatch()

    def reopen_road(self, u: int, v: int) -> None:
        """Reopen a road now (user command)."""
        self._handle(Event(self.now, EventKind.ROAD_REOPENED, road=(u, v)))
        if self.dispatch_needed:
            self._dispatch()

    def add_incident(
        self, node: int, incident_type: IncidentType, severity: Severity, note: str = ""
    ) -> Incident:
        """Report a new incident at the current time (user command)."""
        if node not in self.network.nodes:
            raise UnknownNodeError(f"Unknown junction {node}")
        rng = random.Random(self._seed * 1_000_003 + self._next_manual)
        incident = make_incident(
            self._next_manual, IncidentSpec(self.now, node, incident_type, severity), rng
        )
        incident.id = f"INC-M{self._next_manual:02d}"
        for request in incident.requests:
            request.incident_id = incident.id
        incident.note = note
        self._next_manual += 1
        self._future[incident.id] = incident
        self._handle(Event(self.now, EventKind.INCIDENT_REPORTED, incident.id))
        self._dispatch()
        return incident

    def withdraw_incident(self, incident_id: str) -> None:
        """Remove an incident that no unit has been sent to yet (undo of ``add_incident``)."""
        incident = self.incidents.get(incident_id)
        if incident is None:
            raise CommandError(f"Unknown incident {incident_id}")
        if any(r.status is not RequestStatus.QUEUED for r in incident.requests):
            raise CommandError(
                f"{incident_id} already has units assigned",
                user_message="This incident cannot be undone: units have already been sent.",
            )
        for request in incident.requests:
            if request.id in self.queue:
                self.queue.remove(request.id)
            self.requests.pop(request.id, None)
        del self.incidents[incident_id]
        self.decisions = [d for d in self.decisions if d.incident_id != incident_id]
        self._record("withdrawn", f"{incident_id} withdrawn (undo)", incident_id)

    # ================================================================ queries
    def pending_requests(self) -> list[Request]:
        """Return queued requests in the order they would be served."""
        return [self.requests[rid] for rid in self.queue.keys_in_order()]

    def active_incidents(self) -> list[Incident]:
        """Return incidents that are reported but not yet resolved."""
        return [
            i
            for i in self.incidents.values()
            if i.status not in (IncidentStatus.RESOLVED, IncidentStatus.UNREACHABLE)
        ]

    def available_units(self) -> list[Unit]:
        """Return units that can take a new job (idle or heading home)."""
        return [
            u
            for u in self.units.values()
            if u.status in (UnitStatus.AVAILABLE, UnitStatus.RETURNING)
        ]

    def latest_decision(self, incident_id: str) -> list[Decision]:
        """Return the decisions recorded for an incident, newest last."""
        return [d for d in self.decisions if d.incident_id == incident_id]

    @property
    def finished(self) -> bool:
        """True when nothing is scheduled and every incident is closed."""
        return len(self._events) == 0 and not self.active_incidents()

    # ================================================================ event handling
    def _handle(self, event: Event) -> None:
        handler = {
            EventKind.INCIDENT_REPORTED: self._on_incident_reported,
            EventKind.UNIT_ARRIVED: self._on_unit_arrived,
            EventKind.SERVICE_COMPLETE: self._on_service_complete,
            EventKind.UNIT_RETURNED: self._on_unit_returned,
            EventKind.ROAD_CLOSED: self._on_road_closed,
            EventKind.ROAD_REOPENED: self._on_road_reopened,
            EventKind.REPOSITION: self._on_reposition,
        }[event.kind]
        handler(event)

    def _on_incident_reported(self, event: Event) -> None:
        incident = self._future.pop(event.subject)
        self.incidents[incident.id] = incident
        for request in incident.requests:
            self.requests[request.id] = request
            self.queue.push(request.id, self.strategy.queue_priority(request, self.now))
        sector = self.network.sector_of(incident.node)
        self._record(
            "incident",
            f"{incident.id} {incident.title} ({incident.severity.label}) reported "
            f"in sector {sector:02d}",
            incident.id,
        )
        self.dispatch_needed = True

    def _on_unit_arrived(self, event: Event) -> None:
        unit = self.units[event.subject]
        if event.trip_id != unit.trip_id or unit.request_id is None:
            return  # stale event from an old trip
        request = self.requests[unit.request_id]
        incident = self.incidents[request.incident_id]
        unit.status = UnitStatus.ON_SCENE
        unit.current_node = request.node
        unit.route, unit.route_times = (), ()
        request.status = RequestStatus.ON_SCENE
        request.arrived_at = self.now
        if incident.first_arrival is None:
            incident.first_arrival = self.now
        incident.status = IncidentStatus.ON_SCENE
        self._events.schedule(
            Event(
                self.now + incident.service_times[unit.type],
                EventKind.SERVICE_COMPLETE,
                unit.id,
                unit.trip_id,
            )
        )
        self._record(
            "arrived",
            f"{unit.id} arrived at {incident.id} "
            f"({explain.fmt_minutes(self.now - request.reported_at)} after the call)",
            incident.id,
        )

    def _on_service_complete(self, event: Event) -> None:
        unit = self.units[event.subject]
        if event.trip_id != unit.trip_id or unit.request_id is None:
            return
        request = self.requests[unit.request_id]
        incident = self.incidents[request.incident_id]
        request.status = RequestStatus.DONE
        request.completed_at = self.now
        unit.busy_seconds += self.now - self._busy_since.pop(unit.id, self.now)
        unit.request_id = None
        self._send_home(unit)
        self._update_incident_status(incident)
        self.dispatch_needed = True

    def _on_unit_returned(self, event: Event) -> None:
        unit = self.units[event.subject]
        if event.trip_id != unit.trip_id:
            return
        unit.status = UnitStatus.AVAILABLE
        if unit.route:
            unit.current_node = unit.route[-1]
        unit.route, unit.route_times = (), ()
        self.dispatch_needed = True

    def _on_road_closed(self, event: Event) -> None:
        assert event.road is not None
        u, v = event.road
        if not self.network.close_road(u, v):
            return  # already closed
        self._reach_cache.clear()
        self._record("closure", f"Road {u}-{v} closed", f"{u}-{v}")
        for unit in self.units.values():
            if unit.status in (UnitStatus.EN_ROUTE, UnitStatus.RETURNING):
                self._reroute_if_blocked(unit)
        self.dispatch_needed = True

    def _on_road_reopened(self, event: Event) -> None:
        assert event.road is not None
        u, v = event.road
        if not self.network.reopen_road(u, v):
            return
        self._reach_cache.clear()
        self._record("reopen", f"Road {u}-{v} reopened", f"{u}-{v}")
        for request in self.requests.values():  # give unreachable calls another chance
            if request.status is RequestStatus.UNREACHABLE:
                request.status = RequestStatus.QUEUED
                self.queue.push(request.id, self.strategy.queue_priority(request, self.now))
                incident = self.incidents[request.incident_id]
                if incident.status is IncidentStatus.UNREACHABLE:
                    incident.status = IncidentStatus.QUEUED
        self.dispatch_needed = True

    def _on_reposition(self, event: Event) -> None:
        """Re-plan standby points and move idle units there (V6 pre-positioning)."""
        interval = self.strategy.reposition_interval_s
        if not interval:
            return
        if len(self._events) > 0:  # keep re-planning while anything else is still to happen
            self._events.schedule(Event(self.now + interval, EventKind.REPOSITION))
        allowed = self._standby_candidates()
        plan = preposition.plan_standby(
            self.network,
            self.units.values(),
            self.incidents.values(),
            self.now,
            self._seed,
            allowed,
        )
        moved = 0
        for unit_id, node in plan.items():
            unit = self.units[unit_id]
            if unit.standby_node == node:
                continue
            unit.standby_node = node
            if unit.status in (UnitStatus.AVAILABLE, UnitStatus.RETURNING):
                self._send_home(unit, purpose="reposition")
                moved += 1
        if moved:
            self._record(
                "reposition",
                f"{moved} idle unit(s) moved to standby points near recent incident clusters",
            )
            self.dispatch_needed = True

    def _standby_candidates(self) -> set[int]:
        """Junctions every station can reach and return from (recomputed if roads change)."""
        version = self.network.version
        if self._standby_allowed is None or self._standby_allowed[0] != version:
            allowed = set(self.network.nodes)
            for node in {s.node for s in self.network.stations}:
                allowed &= routing.reachable_from(self.network, node)
                allowed &= routing.reaching(self.network, node)
            self._standby_allowed = (version, allowed)
        return self._standby_allowed[1]

    # ================================================================ dispatch
    def _dispatch(self) -> None:
        self.dispatch_needed = False
        for rid in self.queue.keys_in_order():  # aging may change the order
            self.queue.update(rid, self.strategy.queue_priority(self.requests[rid], self.now))
        self._mark_unreachable()
        pending = self.pending_requests()
        available = sorted(self.available_units(), key=lambda u: u.id)
        if pending and available:
            ctx = DispatchContext(self.network, self.now, self.stats, self.can_reach)
            started = _time.perf_counter()
            result = self.strategy.allocate(pending, available, ctx)
            self.stats.compute_s += _time.perf_counter() - started
            self.stats.rounds += 1
            sent = {a.request.id for a in result.assignments if self._send(a)}
            self.decisions.extend(d for d in result.decisions if d.request_id in sent)
        for position, request in enumerate(self.pending_requests(), start=1):
            if request.id not in self._explained_waiting:
                self._explained_waiting.add(request.id)
                self.decisions.append(
                    Decision(
                        self.now,
                        request.incident_id,
                        request.id,
                        self.strategy.name,
                        None,
                        None,
                        None,
                        None,
                        explain.waiting_reason(request, position),
                    )
                )

    def can_reach(self, from_node: int, to_node: int) -> bool:
        """Return True if an open route exists from ``from_node`` to ``to_node``."""
        if to_node not in self._reach_cache:
            self._reach_cache[to_node] = routing.reaching(self.network, to_node)
        return from_node in self._reach_cache[to_node]

    def _mark_unreachable(self) -> None:
        """Flag queued requests that no unit of the right type could ever reach."""
        for request in self.pending_requests():
            bases = [u.base_node for u in self.units.values() if u.type == request.unit_type] + [
                u.location_at(self.now)[0]
                for u in self.units.values()
                if u.type == request.unit_type
            ]
            if not any(self.can_reach(b, request.node) for b in bases):
                self.queue.remove(request.id)
                request.status = RequestStatus.UNREACHABLE
                self.decisions.append(
                    Decision(
                        self.now,
                        request.incident_id,
                        request.id,
                        self.strategy.name,
                        None,
                        None,
                        None,
                        None,
                        explain.unreachable_reason(request),
                    )
                )
                self._record("unreachable", f"{request.id} unreachable", request.incident_id)
                self._update_incident_status(self.incidents[request.incident_id])

    def _send(self, assignment: Assignment) -> bool:
        """Start a unit's trip to its assigned request; False if no route exists."""
        unit, request = assignment.unit, assignment.request
        node, extra = unit.location_at(self.now)
        depart = self.now + extra
        path = assignment.path
        if not path or path[0] != node or path[-1] != request.node:
            result = routing.astar(self.network, node, request.node, depart)
            self.stats.searches += 1
            self.stats.explored_nodes += result.explored
            if not result.found:
                return False
            path = result.path
        self._start_trip(unit, path, depart, "incident", request.id)
        self.queue.remove(request.id)
        request.status = RequestStatus.ASSIGNED
        request.assigned_unit = unit.id
        request.dispatched_at = self.now
        request.eta_estimate_s = assignment.eta_estimate_s
        unit.status = UnitStatus.EN_ROUTE
        unit.request_id = request.id
        self._busy_since.setdefault(unit.id, self.now)
        incident = self.incidents[request.incident_id]
        if incident.status is IncidentStatus.QUEUED:
            incident.status = IncidentStatus.DISPATCHED
        self._events.schedule(
            Event(unit.route_times[-1], EventKind.UNIT_ARRIVED, unit.id, unit.trip_id)
        )
        self._record(
            "dispatch",
            f"{unit.id} dispatched to {incident.id} ({incident.severity.label} "
            f"{incident.title.lower()}), ETA "
            f"{explain.fmt_minutes(unit.route_times[-1] - self.now)}",
            incident.id,
        )
        return True

    # ================================================================ trips
    def _start_trip(
        self,
        unit: Unit,
        path: tuple[int, ...],
        depart: float,
        purpose: str,
        request_id: str | None,
    ) -> None:
        """Give a unit a new route, keeping the segment it is currently driving."""
        times = routing.arrival_times(self.network, path, depart)
        prefix_path: tuple[int, ...] = ()
        prefix_times: tuple[float, ...] = ()
        if unit.route and self.now < unit.route_times[-1]:
            i = lower_bound(unit.route_times, self.now)  # index of the next junction
            prefix_path, prefix_times = unit.route[:i], unit.route_times[:i]
        unit.route = prefix_path + path
        unit.route_times = prefix_times + times
        unit.trip_id += 1
        self.trips.append(
            Trip(unit.id, self.now, unit.route, unit.route_times, purpose, request_id)
        )

    def _send_home(self, unit: Unit, purpose: str = "return") -> None:
        """Send a unit back to its station or standby point."""
        target = unit.base_node
        if unit.current_node == target:
            unit.status = UnitStatus.AVAILABLE
            unit.route, unit.route_times = (), ()
            return
        result = routing.astar(self.network, unit.current_node, target, self.now)
        if not result.found:  # cut off: wait where it is
            unit.status = UnitStatus.AVAILABLE
            unit.route, unit.route_times = (), ()
            return
        self._start_trip(unit, result.path, self.now, purpose, None)
        unit.status = UnitStatus.RETURNING
        self._events.schedule(
            Event(unit.route_times[-1], EventKind.UNIT_RETURNED, unit.id, unit.trip_id)
        )

    def _reroute_if_blocked(self, unit: Unit) -> None:
        """Re-plan a moving unit whose remaining route uses a closed road (SIM-07)."""
        if not unit.route or self.now >= unit.route_times[-1]:
            return
        i = lower_bound(unit.route_times, self.now)  # next junction index
        ahead = unit.route[i:]
        if all(self.network.is_open(a, b) for a, b in pairwise(ahead)):
            return
        node, depart, destination = unit.route[i], unit.route_times[i], unit.route[-1]
        old_arrival = unit.route_times[-1]
        result = routing.astar(self.network, node, destination, depart)
        self.stats.searches += 1
        self.stats.explored_nodes += result.explored
        if result.found:
            unit.route = unit.route[:i] + result.path
            unit.route_times = unit.route_times[:i] + routing.arrival_times(
                self.network, result.path, depart
            )
            unit.trip_id += 1
            purpose = "incident" if unit.status is UnitStatus.EN_ROUTE else "return"
            self.trips.append(
                Trip(unit.id, self.now, unit.route, unit.route_times, purpose, unit.request_id)
            )
            kind = (
                EventKind.UNIT_ARRIVED
                if unit.status is UnitStatus.EN_ROUTE
                else EventKind.UNIT_RETURNED
            )
            self._events.schedule(Event(unit.route_times[-1], kind, unit.id, unit.trip_id))
            text = explain.reroute_reason(
                unit.id, old_arrival - self.now, unit.route_times[-1] - self.now
            )
            self._record("reroute", text, unit.request_id or unit.id)
            if unit.request_id:
                request = self.requests[unit.request_id]
                self.decisions.append(
                    Decision(
                        self.now,
                        request.incident_id,
                        request.id,
                        self.strategy.name,
                        unit.id,
                        unit.route_times[-1] - self.now,
                        None,
                        None,
                        text,
                    )
                )
            return
        # No way through: stop at the next junction; hand the job back to the queue.
        unit.route, unit.route_times = unit.route[: i + 1], unit.route_times[: i + 1]
        unit.trip_id += 1
        if unit.status is UnitStatus.EN_ROUTE and unit.request_id:
            request = self.requests[unit.request_id]
            request.status = RequestStatus.QUEUED
            request.assigned_unit = None
            self.queue.push(request.id, self.strategy.queue_priority(request, self.now))
            unit.request_id = None
            self._busy_since.pop(unit.id, None)
        unit.status = UnitStatus.RETURNING
        self._events.schedule(
            Event(unit.route_times[-1], EventKind.UNIT_RETURNED, unit.id, unit.trip_id)
        )
        self._record("reroute", f"{unit.id} stopped: no open route ahead", unit.id)

    # ================================================================ helpers
    def _update_incident_status(self, incident: Incident) -> None:
        statuses = {r.status for r in incident.requests}
        if statuses <= {RequestStatus.DONE, RequestStatus.UNREACHABLE}:
            if RequestStatus.DONE in statuses:
                incident.status = IncidentStatus.RESOLVED
                incident.resolved_at = self.now
                self._record("resolved", f"{incident.id} resolved", incident.id)
            else:
                incident.status = IncidentStatus.UNREACHABLE

    def _record(self, kind: str, text: str, ref: str = "") -> None:
        entry = LogEntry(self.now, kind, text, ref)
        self.log.append(entry)
        for listener in self.listeners:
            listener(entry)
