"""Domain entities for NEXUS (object-oriented paradigm).

Value objects that never change after creation (``Node``, ``Road``, ``Station``,
``Decision``) are frozen dataclasses. Entities whose state changes during a
simulation (``Unit``, ``Incident``, ``Request``) are ordinary dataclasses whose
state is changed only by the simulation engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum, StrEnum

from nexus import config
from nexus.algorithms.search import lower_bound

# ------------------------------------------------------------------ enumerations


class IncidentType(StrEnum):
    """Kinds of emergency the city produces."""

    MEDICAL = "medical"
    FIRE = "fire"
    TRAFFIC = "traffic"
    CRIME = "crime"

    @property
    def required_units(self) -> tuple[UnitType, ...]:
        """Unit types that must attend, one request each."""
        return tuple(UnitType(u) for u in config.INCIDENT_REQUIREMENTS[self.value])


class Severity(IntEnum):
    """Severity levels; a lower number means more urgent."""

    CRITICAL = 1
    HIGH = 2
    MODERATE = 3
    LOW = 4

    @property
    def weight(self) -> float:
        """Importance weight used by the Hungarian cost function."""
        return config.SEVERITY_WEIGHT[self.name.lower()]

    @property
    def label(self) -> str:
        """Human-readable name, e.g. ``"Critical"``."""
        return self.name.capitalize()


class UnitType(StrEnum):
    """Kinds of response vehicle."""

    AMBULANCE = "ambulance"
    FIRE_ENGINE = "fire_engine"
    POLICE = "police"

    @property
    def label(self) -> str:
        """Human-readable name, e.g. ``"Fire engine"``."""
        return self.value.replace("_", " ").capitalize()

    @property
    def prefix(self) -> str:
        """Call-sign prefix: A, F or P."""
        return {"ambulance": "A", "fire_engine": "F", "police": "P"}[self.value]


class StationType(StrEnum):
    """Kinds of base; each houses one unit type."""

    HOSPITAL = "hospital"
    FIRE_STATION = "fire_station"
    POLICE_STATION = "police_station"

    @property
    def unit_type(self) -> UnitType:
        """The unit type based at this kind of station."""
        return {
            "hospital": UnitType.AMBULANCE,
            "fire_station": UnitType.FIRE_ENGINE,
            "police_station": UnitType.POLICE,
        }[self.value]


class RoadClass(StrEnum):
    """Road hierarchy; determines speed and congestion sensitivity."""

    ARTERIAL = "arterial"
    COLLECTOR = "collector"
    LOCAL = "local"

    @property
    def speed_mps(self) -> float:
        """Free-flow emergency speed in metres per second."""
        return config.ROAD_SPEED_KMH[self.value] / 3.6


class UnitStatus(StrEnum):
    """Lifecycle of a unit: available -> en_route -> on_scene -> returning."""

    AVAILABLE = "available"
    EN_ROUTE = "en_route"
    ON_SCENE = "on_scene"
    RETURNING = "returning"


class IncidentStatus(StrEnum):
    """Lifecycle of an incident."""

    QUEUED = "queued"
    DISPATCHED = "dispatched"
    ON_SCENE = "on_scene"
    RESOLVED = "resolved"
    UNREACHABLE = "unreachable"


class RequestStatus(StrEnum):
    """Lifecycle of one unit request belonging to an incident."""

    QUEUED = "queued"
    ASSIGNED = "assigned"
    ON_SCENE = "on_scene"
    DONE = "done"
    UNREACHABLE = "unreachable"


# ------------------------------------------------------------------ value objects


@dataclass(frozen=True, slots=True)
class Node:
    """A road junction at planar coordinates (metres east, metres north)."""

    id: int
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class Road:
    """A directed road segment from junction ``u`` to junction ``v``."""

    u: int
    v: int
    length_m: float
    road_class: RoadClass
    name: str = ""
    # Worked out once here: searches read it millions of times (found by profiling, E5).
    free_flow_time_s: float = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "free_flow_time_s", self.length_m / self.road_class.speed_mps)


@dataclass(frozen=True, slots=True)
class Station:
    """A hospital, fire station or police station located at a junction."""

    id: str
    name: str
    type: StationType
    node: int


@dataclass(frozen=True, slots=True)
class Decision:
    """An explained dispatch decision, shown in the explanation panel."""

    time_s: float
    incident_id: str
    request_id: str
    strategy: str
    unit_id: str | None
    eta_s: float | None
    runner_up_id: str | None
    runner_up_eta_s: float | None
    reason: str


# ------------------------------------------------------------------ entities


@dataclass
class Request:
    """One unit of a given type that an incident needs."""

    incident_id: str
    unit_type: UnitType
    severity: Severity
    node: int
    reported_at: float
    status: RequestStatus = RequestStatus.QUEUED
    assigned_unit: str | None = None
    dispatched_at: float | None = None
    arrived_at: float | None = None
    completed_at: float | None = None
    eta_estimate_s: float | None = None  # what the strategy expected at dispatch
    primary: bool = True  # False for a support unit (e.g. the ambulance at a fire)

    @property
    def id(self) -> str:
        """Unique id, e.g. ``"INC-007/ambulance"``."""
        return f"{self.incident_id}/{self.unit_type.value}"

    def effective_rank(self, now: float, aging_threshold_s: float | None) -> int:
        """Return the severity rank after aging (1 = most urgent).

        Every full ``aging_threshold_s`` spent waiting promotes the request one
        level, up to HIGH, so low-priority calls cannot wait forever (starvation).
        """
        if aging_threshold_s is None or aging_threshold_s <= 0:
            return int(self.severity)
        if self.severity is Severity.CRITICAL:
            return int(Severity.CRITICAL)
        promotions = int(max(0.0, now - self.reported_at) // aging_threshold_s)
        # Aging stops at HIGH: an old call must never compete with a genuinely
        # critical one (defect D-003).
        return max(int(Severity.HIGH), int(self.severity) - promotions)


@dataclass
class Incident:
    """An emergency at a junction, made of one or more unit requests."""

    id: str
    type: IncidentType
    severity: Severity
    node: int
    reported_at: float
    service_times: dict[UnitType, float]
    note: str = ""
    status: IncidentStatus = IncidentStatus.QUEUED
    first_arrival: float | None = None
    resolved_at: float | None = None
    requests: list[Request] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.requests:
            primary = UnitType(config.PRIMARY_UNIT[self.type.value])
            self.requests = [
                Request(
                    self.id,
                    unit_type,
                    self.severity,
                    self.node,
                    self.reported_at,
                    primary=unit_type is primary,
                )
                for unit_type in self.type.required_units
            ]

    @property
    def response_time_s(self) -> float | None:
        """Seconds from report to the first unit arriving, if one has arrived."""
        if self.first_arrival is None:
            return None
        return self.first_arrival - self.reported_at

    @property
    def title(self) -> str:
        """Short description, e.g. ``"Fire"``, ``"Traffic accident"``."""
        return {"traffic": "Traffic accident", "medical": "Medical emergency"}.get(
            self.type.value, self.type.value.capitalize()
        )


@dataclass
class Unit:
    """A response vehicle and its current trip.

    A trip is stored as the junctions it passes (``route``) and the simulated
    time it reaches each one (``route_times``). Position at any moment is found
    by binary search over ``route_times``.
    """

    id: str
    type: UnitType
    home_station: str
    home_node: int
    current_node: int
    status: UnitStatus = UnitStatus.AVAILABLE
    route: tuple[int, ...] = ()
    route_times: tuple[float, ...] = ()
    trip_id: int = 0
    request_id: str | None = None
    standby_node: int | None = None
    busy_seconds: float = 0.0

    @property
    def base_node(self) -> int:
        """Where the unit waits when idle: its standby point, else its station."""
        return self.standby_node if self.standby_node is not None else self.home_node

    def location_at(self, t: float) -> tuple[int, float]:
        """Return ``(next_junction, seconds_until_reached)`` at time ``t``.

        A unit between two junctions is treated as being at the next one, plus
        the time still needed to reach it. This lets a moving unit be dispatched.
        """
        if not self.route or t >= self.route_times[-1]:
            return (self.route[-1] if self.route else self.current_node), 0.0
        i = lower_bound(self.route_times, t)
        return self.route[i], self.route_times[i] - t

    def segment_at(self, t: float) -> tuple[int, int, float]:
        """Return ``(from_junction, to_junction, fraction_travelled)`` for animation."""
        if not self.route or t >= self.route_times[-1]:
            node = self.route[-1] if self.route else self.current_node
            return node, node, 1.0
        if t <= self.route_times[0]:
            return self.route[0], self.route[0], 1.0
        i = lower_bound(self.route_times, t)
        t0, t1 = self.route_times[i - 1], self.route_times[i]
        fraction = 1.0 if t1 <= t0 else (t - t0) / (t1 - t0)
        return self.route[i - 1], self.route[i], fraction
