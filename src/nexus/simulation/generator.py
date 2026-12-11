"""Seeded generator of incident streams.

Arrivals follow a Poisson process (exponential gaps between calls), the usual
model for independent emergency calls (Banks et al., 2010). Locations are a
mixture: most calls cluster around a few "hot-spots" (markets, junctions), the
rest are spread uniformly - which is what makes pre-positioning worthwhile.

The whole stream is generated up front from one seed, so every dispatch
strategy can be tested on *exactly* the same emergencies (a fair comparison).
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass

from nexus import config
from nexus.domain.models import Incident, IncidentType, Severity, UnitType
from nexus.domain.network import RoadNetwork

HOTSPOT_SHARE = 0.65
HOTSPOT_SPREAD_M = 600.0


@dataclass(frozen=True, slots=True)
class IncidentSpec:
    """An explicitly scripted incident (used by fixed scenarios and tests)."""

    time_s: float
    node: int
    type: IncidentType
    severity: Severity


def _weighted_choice(rng: random.Random, table: dict[str, float]) -> str:
    keys = list(table)
    return rng.choices(keys, weights=[table[k] for k in keys], k=1)[0]


def service_times(rng: random.Random, incident_type: IncidentType) -> dict[UnitType, float]:
    """Draw the on-scene time each required unit will spend."""
    mean = config.SERVICE_TIME_MEAN_S[incident_type.value]
    spread = config.SERVICE_TIME_SPREAD
    return {
        unit_type: mean * rng.uniform(1 - spread, 1 + spread)
        for unit_type in incident_type.required_units
    }


def make_incident(
    index: int,
    spec: IncidentSpec,
    rng: random.Random,
) -> Incident:
    """Create an ``Incident`` with id ``INC-<index>`` from a specification."""
    return Incident(
        id=f"INC-{index:03d}",
        type=spec.type,
        severity=spec.severity,
        node=spec.node,
        reported_at=spec.time_s,
        service_times=service_times(rng, spec.type),
    )


def hotspot_nodes(network: RoadNetwork, seed: int, count: int = 3) -> list[int]:
    """Choose the hot-spot junctions for a city (deterministic for a seed)."""
    rng = random.Random(seed * 7919 + 1)
    return rng.sample(sorted(network.nodes), k=min(count, len(network)))


def generate_incidents(
    network: RoadNetwork,
    seed: int,
    duration_s: float,
    rate_per_hour: float,
    *,
    hotspots: Sequence[int] | None = None,
    scripted: Sequence[IncidentSpec] = (),
) -> list[Incident]:
    """Return a time-ordered list of incidents for one simulation run."""
    rng = random.Random(seed)
    centres = list(hotspots) if hotspots is not None else hotspot_nodes(network, seed)
    nodes = sorted(network.nodes)
    specs: list[IncidentSpec] = list(scripted)

    t = 0.0
    while rate_per_hour > 0:
        t += rng.expovariate(rate_per_hour / 3600.0)  # Poisson process
        if t >= duration_s:
            break
        if centres and rng.random() < HOTSPOT_SHARE:
            centre = network.nodes[rng.choice(centres)]
            node = network.nearest_node(
                rng.gauss(centre.x, HOTSPOT_SPREAD_M), rng.gauss(centre.y, HOTSPOT_SPREAD_M)
            )
        else:
            node = rng.choice(nodes)
        specs.append(
            IncidentSpec(
                t,
                node,
                IncidentType(_weighted_choice(rng, config.INCIDENT_TYPE_PROBABILITY)),
                Severity[_weighted_choice(rng, config.SEVERITY_PROBABILITY).upper()],
            )
        )

    specs.sort(key=lambda s: s.time_s)
    return [make_incident(i + 1, spec, rng) for i, spec in enumerate(specs)]
