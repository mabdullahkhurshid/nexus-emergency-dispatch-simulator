"""Dispatch strategies: interchangeable allocation algorithms (OOP: Strategy pattern).

``DispatchStrategy`` is an abstract base class; each concrete strategy is one
version in the evolution of NEXUS. The simulation engine only ever calls the
base-class interface (``make_queue``, ``queue_priority``, ``allocate``), so a
new algorithm can be added without changing the engine - polymorphism.

V1  FifoNearest       first-come-first-served, nearest unit by straight line
V2  PriorityNearest   most severe first (binary heap), nearest by straight line
V3  PriorityDijkstra  most severe first, quickest unit by real road travel time
V4  PriorityAStar     as V3, but each travel time is found with A* (less search work)
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, ClassVar

from nexus import config
from nexus.algorithms import routing
from nexus.algorithms.priority_queue import BinaryHeap, FifoQueue
from nexus.algorithms.routing import RouteResult
from nexus.dispatch import explain
from nexus.domain.models import Decision, Request, Unit
from nexus.domain.network import RoadNetwork

RequestQueue = BinaryHeap[str] | FifoQueue[str]


@dataclass
class DispatchStats:
    """Work counters, used to compare strategies (experiments E1, E3)."""

    searches: int = 0
    explored_nodes: int = 0
    rounds: int = 0
    compute_s: float = 0.0


@dataclass
class DispatchContext:
    """What a strategy may look at when deciding: the city and the clock."""

    network: RoadNetwork
    now: float
    stats: DispatchStats = field(default_factory=DispatchStats)
    #: ``can_reach(from, to)`` - lets a strategy skip units cut off by closures.
    can_reach: Callable[[int, int], bool] = lambda _a, _b: True

    def origin(self, unit: Unit) -> tuple[int, float]:
        """Return ``(junction, extra_seconds)`` a unit would start a new trip from."""
        return unit.location_at(self.now)


@dataclass(frozen=True, slots=True)
class Assignment:
    """A unit sent to a request, with the estimate the decision was based on."""

    request: Request
    unit: Unit
    eta_estimate_s: float
    path: tuple[int, ...] | None = None  # route if the strategy already found one


@dataclass
class AllocationResult:
    """Output of one dispatch round."""

    assignments: list[Assignment] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)


class DispatchStrategy(ABC):
    """Interface every dispatch algorithm implements."""

    key: ClassVar[str]
    version: ClassVar[str]
    label: ClassVar[str]
    description: ClassVar[str]
    aging_threshold_s: float | None = None
    prepositioning: bool = False

    def make_queue(self) -> RequestQueue:
        """Return the structure that holds waiting requests."""
        return BinaryHeap()

    def queue_priority(self, request: Request, now: float) -> Any:
        """Return the priority of a waiting request (smaller = served first)."""
        return (request.effective_rank(now, self.aging_threshold_s), request.reported_at)

    @abstractmethod
    def allocate(
        self, pending: list[Request], units: list[Unit], ctx: DispatchContext
    ) -> AllocationResult:
        """Match waiting requests (in queue order) to available units."""

    @property
    def name(self) -> str:
        """Display name, e.g. ``"V1 - FIFO, nearest by distance"``."""
        return f"{self.version} - {self.label}"


class GreedyStrategy(DispatchStrategy):
    """Serve requests one at a time, each taking its quickest eligible unit."""

    method: ClassVar[str] = "estimate"

    @abstractmethod
    def estimate(
        self, unit: Unit, request: Request, ctx: DispatchContext
    ) -> tuple[float, tuple[int, ...] | None]:
        """Return ``(eta_seconds, path or None)`` for sending ``unit`` to ``request``."""

    def allocate(
        self, pending: list[Request], units: list[Unit], ctx: DispatchContext
    ) -> AllocationResult:
        """Give each request, in queue order, its best still-free unit."""
        result = AllocationResult()
        free = list(units)
        for request in pending:
            options = []
            for unit in free:
                if unit.type != request.unit_type:
                    continue  # wrong kind of vehicle
                eta, path = self.estimate(unit, request, ctx)
                if math.isfinite(eta):
                    options.append((eta, unit.id, unit, path))
            if not options:
                continue  # stays queued
            options.sort(key=lambda o: (o[0], o[1]))  # quickest, then by id (deterministic)
            eta, _, unit, path = options[0]
            runner_up = (options[1][1], options[1][0]) if len(options) > 1 else None
            free.remove(unit)
            result.assignments.append(Assignment(request, unit, eta, path))
            result.decisions.append(
                Decision(
                    ctx.now,
                    request.incident_id,
                    request.id,
                    self.name,
                    unit.id,
                    eta,
                    runner_up[0] if runner_up else None,
                    runner_up[1] if runner_up else None,
                    explain.chosen_reason(unit.id, eta, runner_up, self.method),
                )
            )
        return result


def straight_line_eta(unit: Unit, request: Request, ctx: DispatchContext) -> float:
    """Estimate arrival time from straight-line distance at an assumed average speed."""
    node, extra = ctx.origin(unit)
    if not ctx.can_reach(node, request.node):
        return math.inf
    return extra + ctx.network.distance(node, request.node) / config.STRAIGHT_LINE_SPEED_MPS


class FifoNearest(GreedyStrategy):
    """V1 baseline: first come, first served; nearest unit as the crow flies."""

    key = "v1"
    version = "V1"
    label = "FIFO, nearest by distance"
    description = (
        "Requests are served strictly in the order they were reported. Each takes the "
        "eligible unit with the shortest straight-line distance."
    )
    method = "straight-line estimate"

    def make_queue(self) -> RequestQueue:
        """Use a plain first-in-first-out queue."""
        return FifoQueue()

    def queue_priority(self, request: Request, now: float) -> Any:
        """Order purely by report time."""
        return request.reported_at

    def estimate(
        self, unit: Unit, request: Request, ctx: DispatchContext
    ) -> tuple[float, tuple[int, ...] | None]:
        """Use the straight-line estimate; no route is computed for the decision."""
        return straight_line_eta(unit, request, ctx), None


class PriorityNearest(GreedyStrategy):
    """V2: most severe request first (heap); still the nearest unit as the crow flies."""

    key = "v2"
    version = "V2"
    label = "Priority queue, nearest by distance"
    description = (
        "Requests are served most-severe first using a binary-heap priority queue "
        "(ties: earliest report). Each takes the eligible unit nearest in a straight line."
    )
    method = "straight-line estimate"

    def estimate(
        self, unit: Unit, request: Request, ctx: DispatchContext
    ) -> tuple[float, tuple[int, ...] | None]:
        """Use the straight-line estimate, as V1 does."""
        return straight_line_eta(unit, request, ctx), None


def network_eta(
    search: Callable[[RoadNetwork, int, int, float], RouteResult],
    unit: Unit,
    request: Request,
    ctx: DispatchContext,
) -> tuple[float, tuple[int, ...] | None]:
    """Return the true road travel time (and route) for a unit, using ``search``."""
    node, extra = ctx.origin(unit)
    if not ctx.can_reach(node, request.node):
        return math.inf, None
    result = search(ctx.network, node, request.node, ctx.now + extra)
    ctx.stats.searches += 1
    ctx.stats.explored_nodes += result.explored
    if not result.found:
        return math.inf, None
    return extra + result.cost_s, result.path


class PriorityDijkstra(GreedyStrategy):
    """V3: most severe first; quickest unit by real travel time (Dijkstra)."""

    key = "v3"
    version = "V3"
    label = "Priority queue, Dijkstra travel time"
    description = (
        "As V2, but each candidate unit's arrival time is the true road travel time "
        "(including congestion and closures), found with Dijkstra's algorithm."
    )
    method = "Dijkstra road travel time"

    def estimate(
        self, unit: Unit, request: Request, ctx: DispatchContext
    ) -> tuple[float, tuple[int, ...] | None]:
        """Run Dijkstra from the unit to the incident."""
        return network_eta(routing.dijkstra, unit, request, ctx)


class PriorityAStar(GreedyStrategy):
    """V4: as V3, but routes are found with A* - same answers, less work."""

    key = "v4"
    version = "V4"
    label = "Priority queue, A* travel time"
    description = (
        "As V3, but travel times are found with A* search, which is guided towards the "
        "incident by an admissible straight-line heuristic and so explores fewer junctions."
    )
    method = "A* road travel time"

    def estimate(
        self, unit: Unit, request: Request, ctx: DispatchContext
    ) -> tuple[float, tuple[int, ...] | None]:
        """Run A* from the unit to the incident."""
        return network_eta(routing.astar, unit, request, ctx)


STRATEGIES: dict[str, type[DispatchStrategy]] = {
    FifoNearest.key: FifoNearest,
    PriorityNearest.key: PriorityNearest,
    PriorityDijkstra.key: PriorityDijkstra,
    PriorityAStar.key: PriorityAStar,
}


def make_strategy(key: str) -> DispatchStrategy:
    """Create a strategy by key (``"v1"`` ... )."""
    return STRATEGIES[key]()
