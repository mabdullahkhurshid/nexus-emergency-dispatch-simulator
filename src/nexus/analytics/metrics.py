"""Performance metrics of a simulation run (used by the KPI bar, reports and E3)."""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from typing import Any

from nexus.domain.models import IncidentStatus, RequestStatus, Severity
from nexus.simulation.engine import SimulationEngine


def percentile(values: Sequence[float], q: float) -> float:
    """Return the ``q``-th percentile (0-100) by linear interpolation; NaN if empty."""
    if not values:
        return math.nan
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    pos = (len(ordered) - 1) * q / 100.0
    low = math.floor(pos)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def _mean(values: Sequence[float]) -> float:
    return statistics.fmean(values) if values else math.nan


@dataclass(frozen=True)
class RunMetrics:
    """Summary of one run; all times in seconds."""

    strategy: str
    incidents: int
    resolved: int
    unreachable: int
    mean_response: float
    p50_response: float
    p95_response: float
    critical_mean: float
    critical_p95: float
    low_wait_mean: float  # queue wait of low-severity requests
    max_queue_wait: float
    eta_error_mean: float  # |estimated - actual| travel time at dispatch
    utilisation: float  # share of unit time spent busy
    dispatch_rounds: int
    searches: int
    explored_nodes: int
    compute_ms: float

    def as_dict(self) -> dict[str, Any]:
        """Return the metrics as a plain dictionary (for CSV / SQLite)."""
        return asdict(self)


def summarize(engine: SimulationEngine) -> RunMetrics:
    """Compute ``RunMetrics`` from an engine (normally after ``run_to_completion``)."""
    incidents = list(engine.incidents.values())
    responses = [i.response_time_s for i in incidents if i.response_time_s is not None]
    critical = [
        i.response_time_s
        for i in incidents
        if i.severity is Severity.CRITICAL and i.response_time_s is not None
    ]
    requests = list(engine.requests.values())
    waits = [r.dispatched_at - r.reported_at for r in requests if r.dispatched_at is not None]
    low_waits = [
        r.dispatched_at - r.reported_at
        for r in requests
        if r.severity is Severity.LOW and r.dispatched_at is not None
    ]
    eta_errors = [
        abs(r.eta_estimate_s - (r.arrived_at - r.dispatched_at))
        for r in requests
        if r.eta_estimate_s is not None
        and r.arrived_at is not None
        and r.dispatched_at is not None
        and r.status is not RequestStatus.QUEUED
    ]
    horizon = max(engine.now, 1.0)
    busy = sum(u.busy_seconds for u in engine.units.values())
    return RunMetrics(
        strategy=engine.strategy.key,
        incidents=len(incidents),
        resolved=sum(i.status is IncidentStatus.RESOLVED for i in incidents),
        unreachable=sum(i.status is IncidentStatus.UNREACHABLE for i in incidents),
        mean_response=_mean(responses),
        p50_response=percentile(responses, 50),
        p95_response=percentile(responses, 95),
        critical_mean=_mean(critical),
        critical_p95=percentile(critical, 95),
        low_wait_mean=_mean(low_waits),
        max_queue_wait=max(waits, default=math.nan),
        eta_error_mean=_mean(eta_errors),
        utilisation=busy / (horizon * max(1, len(engine.units))),
        dispatch_rounds=engine.stats.rounds,
        searches=engine.stats.searches,
        explored_nodes=engine.stats.explored_nodes,
        compute_ms=engine.stats.compute_s * 1000.0,
    )


def live_kpis(engine: SimulationEngine) -> dict[str, float]:
    """Return the five KPI-bar values for the current moment."""
    incidents = list(engine.incidents.values())
    responses = [i.response_time_s for i in incidents if i.response_time_s is not None]
    critical = [
        i.response_time_s
        for i in incidents
        if i.severity is Severity.CRITICAL and i.response_time_s is not None
    ]
    return {
        "active": float(len(engine.active_incidents())),
        "available": float(len(engine.available_units())),
        "avg_response": _mean(responses),
        "resolved": float(sum(i.status is IncidentStatus.RESOLVED for i in incidents)),
        "critical_p95": percentile(critical, 95),
    }
