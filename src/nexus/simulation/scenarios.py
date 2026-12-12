"""Scenario definitions and the factory that builds a ready-to-run simulation.

The six stress scenarios from the test plan (SCN-01 .. SCN-06) plus a standard
day. Every scenario works on either city (synthetic or Lahore): incident
positions and closed roads are chosen from the city itself, never hard-coded.
"""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field
from itertools import pairwise

from nexus.algorithms import routing
from nexus.dispatch.strategies import DispatchStrategy
from nexus.domain.city_sources import (
    generate_synthetic_city,
    is_strongly_connected,
    load_city_json,
)
from nexus.domain.models import Incident, IncidentType, RoadClass, Severity, StationType, Unit
from nexus.domain.network import RoadNetwork
from nexus.errors import ValidationError
from nexus.resources import data_path
from nexus.simulation.engine import ScheduledClosure, SimulationEngine
from nexus.simulation.generator import IncidentSpec, generate_incidents, hotspot_nodes

HOUR = 3600.0


@dataclass(frozen=True)
class Scenario:
    """Parameters of one scenario."""

    key: str
    name: str
    purpose: str
    duration_s: float
    rate_per_hour: float
    units_per_station: int = 2
    grid_size: int = 16
    closures: int = 0
    scripted: str = ""  # name of a scripted incident pattern, if any


SCENARIOS: dict[str, Scenario] = {
    s.key: s
    for s in [
        Scenario("standard", "Standard day", "Typical workload across the city", 4 * HOUR, 12.0),
        Scenario(
            "single",
            "Single incident",
            "Verify basic correctness",
            1 * HOUR,
            0.0,
            scripted="single",
        ),
        Scenario(
            "simultaneous",
            "Multiple simultaneous incidents",
            "Evaluate resource allocation",
            2 * HOUR,
            0.0,
            units_per_station=1,
            scripted="simultaneous",
        ),
        Scenario(
            "closures", "Road closures", "Evaluate route recalculation", 3 * HOUR, 10.0, closures=6
        ),
        Scenario(
            "shortage",
            "Resource shortage",
            "Evaluate priority management",
            3 * HOUR,
            16.0,
            units_per_station=1,
        ),
        Scenario(
            "large", "Large road network", "Evaluate scalability", 2 * HOUR, 15.0, grid_size=71
        ),
        Scenario(
            "repeated",
            "Repeated simulation events",
            "Evaluate stability and consistency",
            120 * HOUR,  # five days: over 10,000 events (SCN-06)
            18.0,
        ),
    ]
}

CITIES = ("synthetic", "lahore")


@dataclass
class ScenarioRun:
    """Everything needed to start an engine."""

    scenario: Scenario
    network: RoadNetwork
    units: list[Unit]
    incidents: list[Incident]
    closures: list[ScheduledClosure]
    hotspots: list[int] = field(default_factory=list)

    def engine(self, strategy: DispatchStrategy) -> SimulationEngine:
        """Create a fresh engine for this run (units are copied, so runs never share state)."""
        units = [Unit(u.id, u.type, u.home_station, u.home_node, u.home_node) for u in self.units]
        incidents = [_copy_incident(i) for i in self.incidents]
        return SimulationEngine(self.network, strategy, units, incidents, self.closures)


def _copy_incident(incident: Incident) -> Incident:
    return Incident(
        incident.id,
        incident.type,
        incident.severity,
        incident.node,
        incident.reported_at,
        dict(incident.service_times),
    )


def create_units(network: RoadNetwork, per_station: int) -> list[Unit]:
    """Create ``per_station`` units at every station, with call-signs A-01, F-01, P-01 ..."""
    counters: Counter[str] = Counter()
    units = []
    for station in network.stations:
        unit_type = station.type.unit_type
        for _ in range(per_station):
            counters[unit_type.prefix] += 1
            unit_id = f"{unit_type.prefix}-{counters[unit_type.prefix]:02d}"
            units.append(Unit(unit_id, unit_type, station.id, station.node, station.node))
    return units


def load_city(city: str, seed: int, grid_size: int = 16) -> RoadNetwork:
    """Return the requested city: ``"synthetic"`` (seeded) or ``"lahore"`` (bundled OSM)."""
    if city == "synthetic":
        return generate_synthetic_city(seed, grid_size)
    if city == "lahore":
        return load_city_json(data_path("lahore.json"))
    raise ValidationError(f"Unknown city {city!r}", user_message=f"Unknown city: {city}")


def busiest_roads(network: RoadNetwork, hotspots: list[int], count: int) -> list[tuple[int, int]]:
    """Return the roads most used on station-to-hot-spot routes (closing them hurts most)."""
    usage: Counter[tuple[int, int]] = Counter()
    for station in network.stations:
        for spot in hotspots:
            path = routing.astar(network, station.node, spot).path
            for a, b in pairwise(path):
                usage[(min(a, b), max(a, b))] += 1

    def road_class(u: int, v: int) -> RoadClass:
        # Real cities have one-way streets, so only one direction may exist (D-008).
        return (network.road(u, v) if network.has_road(u, v) else network.road(v, u)).road_class

    preferred = [
        road for road, _ in usage.most_common() if road_class(*road) is not RoadClass.LOCAL
    ]
    # Skip a road if closing it (with those already chosen) would cut junctions off:
    # on one-way streets that strands incidents no unit can reach (D-008).
    trial = network.copy()
    chosen: list[tuple[int, int]] = []
    for u, v in preferred or [r for r, _ in usage.most_common()]:
        if len(chosen) == count:
            break
        trial.close_road(u, v)
        if is_strongly_connected(trial):
            chosen.append((u, v))
        else:
            trial.reopen_road(u, v)
    return chosen


def _scripted(kind: str, network: RoadNetwork, rng: random.Random) -> list[IncidentSpec]:
    nodes = sorted(network.nodes)
    if kind == "single":
        stations = [s.node for s in network.stations_of(StationType.HOSPITAL)]
        far = max(nodes, key=lambda n: min(network.distance(n, s) for s in stations))
        return [IncidentSpec(60.0, far, IncidentType.MEDICAL, Severity.CRITICAL)]
    if kind == "simultaneous":
        centre = network.nodes[rng.choice(nodes)]
        near = sorted(nodes, key=lambda n: network.distance(n, centre.id))[:60]
        mix = [
            (IncidentType.MEDICAL, Severity.LOW),
            (IncidentType.MEDICAL, Severity.CRITICAL),
            (IncidentType.CRIME, Severity.MODERATE),
            (IncidentType.MEDICAL, Severity.HIGH),
            (IncidentType.TRAFFIC, Severity.CRITICAL),
            (IncidentType.CRIME, Severity.LOW),
            (IncidentType.MEDICAL, Severity.MODERATE),
            (IncidentType.FIRE, Severity.HIGH),
        ]
        picks = rng.sample(near, len(mix))
        return [IncidentSpec(120.0, node, t, s) for node, (t, s) in zip(picks, mix, strict=True)]
    return []


def build_scenario(key: str, city: str = "synthetic", seed: int = 2026) -> ScenarioRun:
    """Build the city, units, incident stream and closures for a scenario."""
    if key not in SCENARIOS:
        raise ValidationError(f"Unknown scenario {key!r}")
    scenario = SCENARIOS[key]
    network = load_city(city, seed, scenario.grid_size)
    rng = random.Random(seed)
    hotspots = hotspot_nodes(network, seed)
    incidents = generate_incidents(
        network,
        seed,
        scenario.duration_s,
        scenario.rate_per_hour,
        hotspots=hotspots,
        scripted=_scripted(scenario.scripted, network, rng),
    )
    closures = []
    if scenario.closures:
        for k, (u, v) in enumerate(busiest_roads(network, hotspots, scenario.closures)):
            close_at = (k + 1) * 15 * 60.0
            reopen_at = close_at + 90 * 60.0 if k % 2 == 0 else None
            closures.append(ScheduledClosure(close_at, u, v, reopen_at))
    return ScenarioRun(
        scenario,
        network,
        create_units(network, scenario.units_per_station),
        incidents,
        closures,
        hotspots,
    )
