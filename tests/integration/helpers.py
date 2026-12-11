"""Builders for small, fully controlled simulations."""

from nexus.domain.models import Incident, IncidentType, Severity, Unit, UnitType
from nexus.simulation.engine import SimulationEngine


def incident(inc_id, node, t, kind=IncidentType.MEDICAL, severity=Severity.HIGH, service=600.0):
    return Incident(
        inc_id,
        kind,
        severity,
        node,
        t,
        {u: service for u in kind.required_units},
    )


def unit(unit_id, kind, node):
    return Unit(unit_id, kind, "S", node, node)


def ambulance(unit_id, node):
    return unit(unit_id, UnitType.AMBULANCE, node)


def engine(network, strategy, units, incidents=(), closures=()):
    return SimulationEngine(network, strategy, units, incidents, closures)
