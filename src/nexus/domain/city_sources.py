"""Factories that build a ``RoadNetwork``: a seeded synthetic city or a JSON file.

The synthetic city is a jittered grid (like many planned districts) with a road
hierarchy: every fourth street is an arterial, every second a collector, the
rest local streets. Some local streets are removed and a few diagonal shortcuts
added so routes are not trivial, but the city is always kept fully connected.

The real-city JSON (Lahore, from OpenStreetMap) is produced once by
``tools/fetch_osm.py`` and bundled, so the application never needs the internet.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from nexus.algorithms.routing import reachable_from, reaching
from nexus.domain.models import RoadClass, StationType
from nexus.domain.network import RoadNetwork
from nexus.errors import ScenarioError, ValidationError

BLOCK_M = 400.0  # distance between grid streets
JITTER_M = 70.0  # random displacement of each junction
REMOVE_LOCAL_SHARE = 0.12
DIAGONAL_SHARE = 0.05
STATION_COUNTS = {
    StationType.HOSPITAL: 3,
    StationType.FIRE_STATION: 3,
    StationType.POLICE_STATION: 4,
}
_STATION_NAMES = {
    StationType.HOSPITAL: [
        "General Hospital",
        "City Hospital",
        "Children's Hospital",
        "Services Hospital",
        "Teaching Hospital",
        "District Hospital",
    ],
    StationType.FIRE_STATION: [
        "Fire Station 1",
        "Fire Station 2",
        "Fire Station 3",
        "Fire Station 4",
        "Fire Station 5",
        "Fire Station 6",
    ],
    StationType.POLICE_STATION: [
        "Police Station North",
        "Police Station South",
        "Police Station East",
        "Police Station West",
        "Police Station Central",
        "Police Station Model Town",
        "Police Station Cantt",
        "Police Station Ravi",
    ],
}


def _road_class(index: int) -> RoadClass:
    if index % 4 == 0:
        return RoadClass.ARTERIAL
    if index % 2 == 0:
        return RoadClass.COLLECTOR
    return RoadClass.LOCAL


def generate_synthetic_city(
    seed: int, grid_size: int = 16, name: str | None = None
) -> RoadNetwork:
    """Build a reproducible synthetic city of ``grid_size`` x ``grid_size`` junctions.

    The same seed always produces exactly the same city (CITY-01).
    """
    if grid_size < 3:
        raise ValidationError("grid_size must be at least 3")
    rng = random.Random(seed)
    network = RoadNetwork(name or f"Synthetic City (seed {seed})")

    def node_id(col: int, row: int) -> int:
        return row * grid_size + col

    for row in range(grid_size):
        for col in range(grid_size):
            network.add_node(
                node_id(col, row),
                col * BLOCK_M + rng.uniform(-JITTER_M, JITTER_M),
                row * BLOCK_M + rng.uniform(-JITTER_M, JITTER_M),
            )

    def connect(a: int, b: int, road_class: RoadClass) -> None:
        # Real roads bend, so a road is 0-15 % longer than the straight line.
        # It is never shorter, which keeps the A* heuristic admissible.
        length = network.distance(a, b) * rng.uniform(1.0, 1.15)
        network.add_road(a, b, length, road_class)

    candidates: list[tuple[int, int, RoadClass]] = []
    for row in range(grid_size):
        for col in range(grid_size):
            if col + 1 < grid_size:  # east-west street along this row
                candidates.append((node_id(col, row), node_id(col + 1, row), _road_class(row)))
            if row + 1 < grid_size:  # north-south street along this column
                candidates.append((node_id(col, row), node_id(col, row + 1), _road_class(col)))

    for a, b, road_class in candidates:
        connect(a, b, road_class)

    # Remove a share of local streets, but never one that would split the city.
    locals_ = [(a, b) for a, b, c in candidates if c is RoadClass.LOCAL]
    rng.shuffle(locals_)
    target = int(len(locals_) * REMOVE_LOCAL_SHARE)
    removed = 0
    for a, b in locals_:
        if removed >= target:
            break
        network.close_road(a, b)  # try it closed ...
        still_connected = len(reachable_from(network, a)) == len(network)
        network.reopen_road(a, b)
        if still_connected:  # ... and only then remove it
            network.remove_road(a, b)
            removed += 1

    # A few diagonal local shortcuts.
    for row in range(grid_size - 1):
        for col in range(grid_size - 1):
            if rng.random() < DIAGONAL_SHARE:
                connect(node_id(col, row), node_id(col + 1, row + 1), RoadClass.LOCAL)

    _place_stations(network, rng)
    return network


def _place_stations(network: RoadNetwork, rng: random.Random) -> None:
    """Spread stations out with farthest-point sampling on arterial junctions."""
    arterial_nodes = sorted({r.u for r in network.roads() if r.road_class is RoadClass.ARTERIAL})
    pool = arterial_nodes or sorted(network.nodes)
    used: list[int] = []
    for kind, count in STATION_COUNTS.items():
        chosen: list[int] = []
        for _ in range(count):
            if not used and not chosen:
                pick = rng.choice(pool)
            else:
                anchors = used + chosen
                # choose the junction furthest from every station placed so far
                pick = max(
                    pool,
                    key=lambda n: (min(network.distance(n, a) for a in anchors), -n),
                )
            chosen.append(pick)
        for i, node in enumerate(chosen):
            prefix = {"hospital": "H", "fire_station": "FS", "police_station": "PS"}[kind.value]
            network.add_station(f"{prefix}{i + 1}", _STATION_NAMES[kind][i], kind, node)
        used.extend(chosen)


# ------------------------------------------------------------------ JSON cities


def load_city_json(path: Path) -> RoadNetwork:
    """Load a bundled city (e.g. Lahore) from the NEXUS JSON format.

    Raises ``ScenarioError`` with a friendly message if the file is missing or
    malformed (OSM-04), so the caller can fall back to the synthetic city.
    """
    try:
        data: dict[str, Any] = json.loads(Path(path).read_text(encoding="utf-8"))
        network = RoadNetwork(str(data["name"]))
        for node_id, x, y in data["nodes"]:
            network.add_node(int(node_id), float(x), float(y))
        for u, v, length, road_class, oneway, road_name in data["roads"]:
            network.add_road(
                int(u),
                int(v),
                float(length),
                RoadClass(road_class),
                oneway=bool(oneway),
                name=str(road_name),
            )
        for station_id, station_name, kind, node in data["stations"]:
            network.add_station(str(station_id), str(station_name), StationType(kind), int(node))
        network.attribution = str(data.get("attribution", ""))
    except FileNotFoundError:
        raise ScenarioError(
            f"City file not found: {path}",
            user_message="The city map file is missing. The synthetic city will be used.",
        ) from None
    except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ScenarioError(
            f"City file {path} is invalid: {exc}",
            user_message="The city map file is damaged. The synthetic city will be used.",
        ) from exc
    return network


def is_strongly_connected(network: RoadNetwork) -> bool:
    """Return True if every junction can reach, and be reached from, every other."""
    if not network.nodes:
        return True
    start = next(iter(network.nodes))
    n = len(network)
    return len(reachable_from(network, start)) == n and len(reaching(network, start)) == n
