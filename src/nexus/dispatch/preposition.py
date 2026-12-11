"""Standby planning for V6: wait where the incidents are.

Every ``interval`` of simulated time, for each unit type:

1. take the incidents of the last few hours that needed that type of unit,
   weighted by severity;
2. cluster their locations with k-means, k = number of units of that type;
3. snap each centre to the nearest junction that every station can reach;
4. match units to standby points with the Hungarian algorithm, minimising the
   total distance the units would have to move (so they don't swap places).

The station itself stays the fallback: with too few recent incidents, nothing
changes.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from nexus.algorithms.assignment import hungarian
from nexus.algorithms.clustering import kmeans
from nexus.domain.models import Incident, Unit, UnitType
from nexus.domain.network import RoadNetwork

WINDOW_S = 3 * 3600.0  # look back this far for incidents
MIN_POINTS_PER_UNIT = 2  # need at least this many recent incidents per unit to move them


def plan_standby(
    network: RoadNetwork,
    units: Iterable[Unit],
    incidents: Iterable[Incident],
    now: float,
    seed: int = 0,
    allowed_nodes: set[int] | None = None,
) -> dict[str, int]:
    """Return ``{unit_id: standby_junction}`` for the units that should move."""
    recent = [i for i in incidents if now - WINDOW_S <= i.reported_at <= now]
    by_type: dict[UnitType, list[Unit]] = {}
    for unit in units:
        by_type.setdefault(unit.type, []).append(unit)
    plan: dict[str, int] = {}
    for unit_type, group in by_type.items():
        relevant = [i for i in recent if unit_type in i.type.required_units]
        if len(relevant) < MIN_POINTS_PER_UNIT * len(group):
            continue
        nodes = network.nodes
        points = np.array([(nodes[i.node].x, nodes[i.node].y) for i in relevant])
        weights = np.array([i.severity.weight for i in relevant], dtype=float)
        result = kmeans(points, len(group), weights, seed=seed)
        targets = [snap(network, x, y, allowed_nodes) for x, y in result.centres]
        cost = [[network.distance(unit.base_node, target) for target in targets] for unit in group]
        for row, col in hungarian(cost):
            plan[group[row].id] = targets[col]
    return plan


def snap(network: RoadNetwork, x: float, y: float, allowed: set[int] | None = None) -> int:
    """Nearest junction to ``(x, y)``, optionally among ``allowed`` junctions only."""
    if allowed is None:
        return network.nearest_node(x, y)
    return min(
        allowed, key=lambda n: (network.nodes[n].x - x) ** 2 + (network.nodes[n].y - y) ** 2
    )
