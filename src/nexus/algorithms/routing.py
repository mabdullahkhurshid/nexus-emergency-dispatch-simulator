"""Route finding on the road network: BFS, Dijkstra and A* (procedural paradigm).

Each search is written once as a *generator* that yields a ``SearchStep`` every
time it settles a junction and finally returns a ``RouteResult``. The Algorithm
Lab consumes the steps to animate the search; ``bfs()``, ``dijkstra()`` and
``astar()`` simply run the generator to the end. Sharing one implementation
guarantees the animation and the dispatcher always agree (test RT-12).

Edge weights are travel times in seconds at the departure time (congestion is
taken as fixed for the length of one trip - a stated simplification).

Algorithms and sources
----------------------
* BFS - fewest junctions, ignores travel time. O(V + E). Cormen et al. (2022).
* Dijkstra (1959) - least travel time. O((V + E) log V) with a binary heap.
* A* - Hart, Nilsson and Raphael (1968): Dijkstra ordered by g(n) + h(n), where
  h(n) = straight-line distance / top speed. Because every road is at least as
  long as the straight line, no vehicle beats top speed and congestion only
  ever slows traffic (factor >= 1), h never overestimates: it is *admissible*,
  so A* still returns the optimal route while settling fewer junctions.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable, Generator
from dataclasses import dataclass
from itertools import pairwise

from nexus import config
from nexus.algorithms.priority_queue import BinaryHeap
from nexus.domain.network import RoadNetwork
from nexus.errors import UnknownNodeError


@dataclass(frozen=True, slots=True)
class RouteResult:
    """Outcome of a search: the route, its travel time and the work done."""

    path: tuple[int, ...]
    cost_s: float
    explored: int
    found: bool
    algorithm: str


@dataclass(frozen=True, slots=True)
class SearchStep:
    """One iteration of a search, used to animate it."""

    current: int  # junction settled at this step
    discovered: tuple[int, ...]  # junctions added to / improved in the frontier
    explored: int  # junctions settled so far


SearchGenerator = Generator[SearchStep, None, RouteResult]
Heuristic = Callable[[int], float]


def no_route(algorithm: str, explored: int = 0) -> RouteResult:
    """Return the result used when the goal cannot be reached (RT-04)."""
    return RouteResult((), float("inf"), explored, False, algorithm)


# ------------------------------------------------------------------ helpers


def _check(network: RoadNetwork, *nodes: int) -> None:
    for node in nodes:
        if node not in network.nodes:
            raise UnknownNodeError(f"Unknown junction {node}")


def _reconstruct(parent: dict[int, int | None], goal: int) -> tuple[int, ...]:
    """Walk the parent links back from the goal to build the path."""
    path = [goal]
    step = parent[goal]
    while step is not None:
        path.append(step)
        step = parent[step]
    path.reverse()
    return tuple(path)


def path_cost(network: RoadNetwork, path: tuple[int, ...], depart_s: float = 0.0) -> float:
    """Return the travel time along ``path`` (every segment must be open)."""
    return sum(network.travel_time(network.road(a, b), depart_s) for a, b in pairwise(path))


def arrival_times(
    network: RoadNetwork, path: tuple[int, ...], depart_s: float
) -> tuple[float, ...]:
    """Return the simulated time a vehicle reaches each junction on ``path``."""
    times = [depart_s]
    for a, b in pairwise(path):
        times.append(times[-1] + network.travel_time(network.road(a, b), depart_s))
    return tuple(times)


def straight_line_heuristic(network: RoadNetwork, goal: int) -> Heuristic:
    """Return h(n): the fastest conceivable time from ``n`` to ``goal`` (admissible)."""
    goal_node = network.nodes[goal]
    nodes = network.nodes
    top_speed = config.MAX_SPEED_MPS

    def h(n: int) -> float:
        node = nodes[n]
        return math.hypot(node.x - goal_node.x, node.y - goal_node.y) / top_speed

    return h


# ------------------------------------------------------------------ BFS


def bfs_steps(
    network: RoadNetwork, source: int, goal: int, depart_s: float = 0.0
) -> SearchGenerator:
    """Breadth-first search: the route with the fewest junctions."""
    _check(network, source, goal)
    parent: dict[int, int | None] = {source: None}
    frontier: deque[int] = deque([source])
    explored = 0
    while frontier:
        current = frontier.popleft()
        explored += 1
        if current == goal:
            path = _reconstruct(parent, goal)
            yield SearchStep(current, (), explored)
            return RouteResult(path, path_cost(network, path, depart_s), explored, True, "BFS")
        discovered = []
        for nxt, _road in network.neighbours(current):
            if nxt not in parent:  # first visit = fewest hops
                parent[nxt] = current
                frontier.append(nxt)
                discovered.append(nxt)
        yield SearchStep(current, tuple(discovered), explored)
    return no_route("BFS", explored)


# ------------------------------------------------------------------ Dijkstra / A*


def _best_first(
    network: RoadNetwork,
    source: int,
    goal: int,
    depart_s: float,
    heuristic: Heuristic | None,
    name: str,
) -> SearchGenerator:
    """Shared core of Dijkstra (no heuristic) and A* (with heuristic).

    ``g[n]`` is the best known travel time from the source to ``n``. The open
    set is ordered by ``g[n] + h(n)``; with ``h = 0`` this is exactly Dijkstra.
    A junction is *settled* when popped: its ``g`` can no longer improve.
    """
    _check(network, source, goal)
    h = heuristic or (lambda _n: 0.0)
    g: dict[int, float] = {source: 0.0}
    parent: dict[int, int | None] = {source: None}
    settled: set[int] = set()
    open_set: BinaryHeap[int] = BinaryHeap()
    open_set.push(source, h(source))
    factors = network.time_factors(depart_s)  # one lookup per search, not per road

    while open_set:
        current, _ = open_set.pop()
        settled.add(current)
        if current == goal:
            yield SearchStep(current, (), len(settled))
            return RouteResult(_reconstruct(parent, goal), g[goal], len(settled), True, name)

        discovered = []
        for nxt, road in network.neighbours(current):
            if nxt in settled:
                continue
            weight = road.free_flow_time_s * factors[road.road_class]
            if weight < 0:
                raise ValueError("Negative travel time - Dijkstra/A* require weights >= 0")
            candidate = g[current] + weight
            if candidate < g.get(nxt, float("inf")):  # relaxation
                g[nxt] = candidate
                parent[nxt] = current
                open_set.push(nxt, candidate + h(nxt))  # push or decrease-key
                discovered.append(nxt)
        yield SearchStep(current, tuple(discovered), len(settled))

    return no_route(name, len(settled))


def dijkstra_steps(
    network: RoadNetwork, source: int, goal: int, depart_s: float = 0.0
) -> SearchGenerator:
    """Dijkstra's algorithm as a step generator."""
    return _best_first(network, source, goal, depart_s, None, "Dijkstra")


def astar_steps(
    network: RoadNetwork, source: int, goal: int, depart_s: float = 0.0
) -> SearchGenerator:
    """Run A* search with the straight-line heuristic, as a step generator."""
    # An unknown goal gets no heuristic; _best_first then raises UnknownNodeError.
    heuristic = straight_line_heuristic(network, goal) if goal in network.nodes else None
    return _best_first(network, source, goal, depart_s, heuristic, "A*")


def run_to_end(steps: SearchGenerator) -> RouteResult:
    """Exhaust a step generator and return its final ``RouteResult``."""
    while True:
        try:
            next(steps)
        except StopIteration as finished:
            result: RouteResult = finished.value
            return result


def bfs(network: RoadNetwork, source: int, goal: int, depart_s: float = 0.0) -> RouteResult:
    """Return the fewest-junction route."""
    return run_to_end(bfs_steps(network, source, goal, depart_s))


def dijkstra(network: RoadNetwork, source: int, goal: int, depart_s: float = 0.0) -> RouteResult:
    """Return the quickest route using Dijkstra's algorithm."""
    return run_to_end(dijkstra_steps(network, source, goal, depart_s))


def astar(network: RoadNetwork, source: int, goal: int, depart_s: float = 0.0) -> RouteResult:
    """Return the quickest route using A* search."""
    return run_to_end(astar_steps(network, source, goal, depart_s))


ALGORITHMS: dict[str, Callable[[RoadNetwork, int, int, float], SearchGenerator]] = {
    "BFS": bfs_steps,
    "Dijkstra": dijkstra_steps,
    "A*": astar_steps,
}


# ------------------------------------------------------------------ many-to-one


def travel_times_to(
    network: RoadNetwork, goal: int, depart_s: float = 0.0
) -> tuple[dict[int, float], dict[int, int]]:
    """Run Dijkstra *backwards* from ``goal`` over incoming roads.

    Returns ``(time, next_hop)``: ``time[n]`` is the quickest travel time from
    junction ``n`` to ``goal`` and ``next_hop[n]`` is the next junction on that
    route. One run gives the ETA of *every* unit to one incident, instead of one
    search per unit - the enhancement used by the Hungarian dispatcher.
    """
    _check(network, goal)
    time: dict[int, float] = {goal: 0.0}
    next_hop: dict[int, int] = {}
    settled: set[int] = set()
    heap: BinaryHeap[int] = BinaryHeap()
    heap.push(goal, 0.0)
    factors = network.time_factors(depart_s)
    while heap:
        current, _ = heap.pop()
        settled.add(current)
        for prev, road in network.predecessors(current):
            if prev in settled:
                continue
            candidate = time[current] + road.free_flow_time_s * factors[road.road_class]
            if candidate < time.get(prev, float("inf")):
                time[prev] = candidate
                next_hop[prev] = current
                heap.push(prev, candidate)
    return time, next_hop


def path_via_next_hop(next_hop: dict[int, int], start: int, goal: int) -> tuple[int, ...]:
    """Follow ``next_hop`` links from ``start`` to ``goal`` (from ``travel_times_to``)."""
    path = [start]
    while path[-1] != goal:
        path.append(next_hop[path[-1]])
    return tuple(path)


def reachable_from(network: RoadNetwork, source: int) -> set[int]:
    """Return every junction reachable from ``source`` along open roads (BFS)."""
    seen = {source}
    frontier: deque[int] = deque([source])
    while frontier:
        current = frontier.popleft()
        for nxt, _ in network.neighbours(current):
            if nxt not in seen:
                seen.add(nxt)
                frontier.append(nxt)
    return seen


def reaching(network: RoadNetwork, target: int) -> set[int]:
    """Return every junction that can reach ``target`` along open roads (reverse BFS)."""
    seen = {target}
    frontier: deque[int] = deque([target])
    while frontier:
        current = frontier.popleft()
        for prev, _ in network.predecessors(current):
            if prev not in seen:
                seen.add(prev)
                frontier.append(prev)
    return seen
