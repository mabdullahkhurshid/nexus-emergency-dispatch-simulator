"""The road network: a directed, weighted graph of junctions and roads.

Stored as adjacency maps (``dict[node, dict[neighbour, Road]]``) in both
directions, which gives O(1) edge look-up and O(degree) neighbour iteration.
The reverse map lets the dispatcher run Dijkstra *backwards* from an incident
to find every unit's travel time in one pass (see ``routing.travel_times_to``).
"""

from __future__ import annotations

import math
from collections.abc import Iterator

from nexus import config
from nexus.algorithms.search import floor_index
from nexus.domain.models import Node, Road, RoadClass, Station, StationType
from nexus.errors import UnknownNodeError, UnknownRoadError, ValidationError

_BAND_STARTS = tuple(start for start, _ in config.CONGESTION_BANDS)
_BAND_FACTORS = tuple(factor for _, factor in config.CONGESTION_BANDS)


def congestion_factor(hour_of_day: float, road_class: RoadClass) -> float:
    """Return the travel-time multiplier (always >= 1) for a road at a time of day.

    The band is found by binary search over the sorted band start hours.
    """
    hour = hour_of_day % 24.0
    band = _BAND_FACTORS[floor_index(_BAND_STARTS, hour)]
    sensitivity = config.CONGESTION_SENSITIVITY[road_class.value]
    return 1.0 + (band - 1.0) * sensitivity


# Multiplier for every (band, road class), worked out once at import (E5 optimisation).
_FACTOR_TABLE: tuple[dict[RoadClass, float], ...] = tuple(
    {cls: 1.0 + (band - 1.0) * config.CONGESTION_SENSITIVITY[cls.value] for cls in RoadClass}
    for band in _BAND_FACTORS
)


class RoadNetwork:
    """A city road graph with stations, closures and time-dependent travel times."""

    def __init__(self, name: str = "City", start_hour: float = config.DEFAULT_START_HOUR):
        self.name = name
        self.start_hour = start_hour
        self.nodes: dict[int, Node] = {}
        self._out: dict[int, dict[int, Road]] = {}
        self._in: dict[int, dict[int, Road]] = {}
        self._closed: set[tuple[int, int]] = set()
        self.stations: list[Station] = []
        self.sectors: tuple[int, int] = (4, 4)  # grid used to label sectors 01-16
        self._bounds: tuple[float, float, float, float] | None = None
        self.attribution = ""  # data licence notice, e.g. for OpenStreetMap
        # Goes up whenever roads change, so cached route searches know they are stale.
        self.version = 0

    # -------------------------------------------------------------- building
    def add_node(self, node_id: int, x: float, y: float) -> Node:
        """Add a junction and return it."""
        node = Node(node_id, x, y)
        self.nodes[node_id] = node
        self._bounds = None
        self._out.setdefault(node_id, {})
        self._in.setdefault(node_id, {})
        return node

    def add_road(
        self,
        u: int,
        v: int,
        length_m: float,
        road_class: RoadClass = RoadClass.LOCAL,
        *,
        oneway: bool = False,
        name: str = "",
    ) -> None:
        """Add a road from ``u`` to ``v`` (and back, unless ``oneway``)."""
        self._require_node(u)
        self._require_node(v)
        if length_m <= 0 or not math.isfinite(length_m):
            raise ValidationError(f"Road {u}->{v} has invalid length {length_m!r}")
        directions = [(u, v)] if oneway else [(u, v), (v, u)]
        self.version += 1
        for a, b in directions:
            road = Road(a, b, length_m, road_class, name)
            self._out[a][b] = road
            self._in[b][a] = road

    def remove_road(self, u: int, v: int) -> None:
        """Delete the road between ``u`` and ``v`` (both directions) permanently."""
        if not (self.has_road(u, v) or self.has_road(v, u)):
            raise UnknownRoadError(f"No road between {u} and {v}")
        self.version += 1
        for a, b in ((u, v), (v, u)):
            self._out[a].pop(b, None)
            self._in[b].pop(a, None)
            self._closed.discard((a, b))

    def add_station(self, station_id: str, name: str, kind: StationType, node: int) -> Station:
        """Place a station at a junction."""
        self._require_node(node)
        station = Station(station_id, name, kind, node)
        self.stations.append(station)
        return station

    def copy(self) -> RoadNetwork:
        """Return an independent copy (closures on the copy do not affect the original)."""
        twin = RoadNetwork(self.name, self.start_hour)
        twin.nodes = dict(self.nodes)
        twin._out = {u: dict(out) for u, out in self._out.items()}
        twin._in = {v: dict(inc) for v, inc in self._in.items()}
        twin._closed = set(self._closed)
        twin.stations = list(self.stations)
        twin.sectors = self.sectors
        twin.attribution = self.attribution
        twin.version = self.version
        return twin

    # -------------------------------------------------------------- queries
    def __len__(self) -> int:
        return len(self.nodes)

    @property
    def road_count(self) -> int:
        """Number of directed road segments."""
        return sum(len(out) for out in self._out.values())

    def roads(self) -> Iterator[Road]:
        """Yield every directed road segment, open or closed."""
        for out in self._out.values():
            yield from out.values()

    def road(self, u: int, v: int) -> Road:
        """Return the road from ``u`` to ``v``."""
        try:
            return self._out[u][v]
        except KeyError:
            raise UnknownRoadError(f"No road {u}->{v}") from None

    def has_road(self, u: int, v: int) -> bool:
        """Return True if a road from ``u`` to ``v`` exists (open or closed)."""
        return v in self._out.get(u, {})

    def neighbours(self, u: int) -> Iterator[tuple[int, Road]]:
        """Yield ``(v, road)`` for every *open* road leaving ``u``."""
        for v, road in self._out[u].items():
            if (u, v) not in self._closed:
                yield v, road

    def predecessors(self, v: int) -> Iterator[tuple[int, Road]]:
        """Yield ``(u, road)`` for every *open* road arriving at ``v``."""
        for u, road in self._in[v].items():
            if (u, v) not in self._closed:
                yield u, road

    def hour_at(self, sim_time_s: float) -> float:
        """Convert simulation seconds to an hour of the day."""
        return (self.start_hour + sim_time_s / 3600.0) % 24.0

    def band_at(self, sim_time_s: float) -> int:
        """Index of the congestion band in force at ``sim_time_s``."""
        return floor_index(_BAND_STARTS, self.hour_at(sim_time_s))

    def time_factors(self, sim_time_s: float) -> dict[RoadClass, float]:
        """Congestion multiplier per road class at ``sim_time_s`` (look up once per search)."""
        return _FACTOR_TABLE[self.band_at(sim_time_s)]

    def travel_time(self, road: Road, sim_time_s: float = 0.0) -> float:
        """Travel time in seconds along ``road`` when starting at ``sim_time_s``."""
        return road.free_flow_time_s * _FACTOR_TABLE[self.band_at(sim_time_s)][road.road_class]

    def distance(self, a: int, b: int) -> float:
        """Straight-line distance between two junctions in metres."""
        na, nb = self.nodes[a], self.nodes[b]
        return math.hypot(na.x - nb.x, na.y - nb.y)

    def nearest_node(self, x: float, y: float) -> int:
        """Return the junction closest to a point (linear scan, O(n))."""
        if not self.nodes:
            raise UnknownNodeError("The network has no junctions")
        return min(self.nodes.values(), key=lambda n: (n.x - x) ** 2 + (n.y - y) ** 2).id

    def bounds(self) -> tuple[float, float, float, float]:
        """Return ``(min_x, min_y, max_x, max_y)`` of all junctions (cached)."""
        if self._bounds is None:
            xs = [n.x for n in self.nodes.values()]
            ys = [n.y for n in self.nodes.values()]
            self._bounds = (min(xs), min(ys), max(xs), max(ys))
        return self._bounds

    def sector_of(self, node_id: int) -> int:
        """Return the 1-based sector number (01-16 on a 4x4 grid) of a junction."""
        min_x, min_y, max_x, max_y = self.bounds()
        cols, rows = self.sectors
        node = self.nodes[node_id]
        col = min(cols - 1, int((node.x - min_x) / max(1e-9, max_x - min_x) * cols))
        row = min(rows - 1, int((max_y - node.y) / max(1e-9, max_y - min_y) * rows))
        return row * cols + col + 1

    # -------------------------------------------------------------- closures
    def close_road(self, u: int, v: int) -> list[tuple[int, int]]:
        """Close the road between ``u`` and ``v`` in both directions.

        Returns the directed segments that were newly closed.
        """
        if not (self.has_road(u, v) or self.has_road(v, u)):
            raise UnknownRoadError(
                f"No road between {u} and {v}", user_message="That road does not exist."
            )
        closed = []
        for a, b in ((u, v), (v, u)):
            if self.has_road(a, b) and (a, b) not in self._closed:
                self._closed.add((a, b))
                closed.append((a, b))
        if closed:
            self.version += 1
        return closed

    def reopen_road(self, u: int, v: int) -> list[tuple[int, int]]:
        """Reopen the road between ``u`` and ``v``; returns segments reopened."""
        if not (self.has_road(u, v) or self.has_road(v, u)):
            raise UnknownRoadError(f"No road between {u} and {v}")
        reopened = [(a, b) for a, b in ((u, v), (v, u)) if (a, b) in self._closed]
        for seg in reopened:
            self._closed.discard(seg)
        if reopened:
            self.version += 1
        return reopened

    def is_open(self, u: int, v: int) -> bool:
        """Return True if the road ``u -> v`` exists and is open."""
        return self.has_road(u, v) and (u, v) not in self._closed

    @property
    def closed_roads(self) -> frozenset[tuple[int, int]]:
        """Directed segments currently closed."""
        return frozenset(self._closed)

    # -------------------------------------------------------------- helpers
    def stations_of(self, kind: StationType) -> list[Station]:
        """Return the stations of one kind."""
        return [s for s in self.stations if s.type is kind]

    def _require_node(self, node_id: int) -> None:
        if node_id not in self.nodes:
            raise UnknownNodeError(f"Unknown junction {node_id}")
