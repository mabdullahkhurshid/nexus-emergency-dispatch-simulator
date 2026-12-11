"""SCN-01 .. SCN-06: the six required test scenarios, end to end."""

import time
import tracemalloc
from itertools import pairwise

import pytest

from nexus.algorithms import routing
from nexus.algorithms.assignment import greedy_assignment, total_cost
from nexus.analytics.metrics import summarize
from nexus.dispatch.strategies import make_strategy
from nexus.domain.models import Severity
from nexus.simulation.scenarios import build_scenario

LARGE_BUDGET_S = 30.0  # SCN-05 budget for one run on 5,000 junctions (set in Phase 9)


def test_scn01_single_incident():
    engine = build_scenario("single", seed=2026).engine(make_strategy("v5"))
    engine.run_to_completion()
    incident = next(iter(engine.incidents.values()))
    first = min((r for r in incident.requests if r.primary), key=lambda r: r.dispatched_at or 0)
    unit = engine.units[first.assigned_unit]
    decision = next(d for d in engine.decisions if d.request_id == first.id)
    assert decision.reason  # explanation present
    trip = next(t for t in engine.trips if t.request_id == first.id)
    best = routing.dijkstra(engine.network, trip.path[0], incident.node, trip.start_s)
    actual = trip.times[-1] - trip.times[0]
    assert actual == pytest.approx(best.cost_s, rel=1e-6)  # optimal route
    assert unit.type == first.unit_type


def test_scn02_simultaneous_no_double_booking_and_hungarian_beats_greedy():
    engine = build_scenario("simultaneous", seed=2026).engine(make_strategy("v5"))
    engine.run_until(121)
    busy = [r.assigned_unit for r in engine.requests.values() if r.assigned_unit]
    assert len(busy) == len(set(busy))  # no unit assigned twice at once
    import random

    rng = random.Random(1)
    for _ in range(50):
        n, m = rng.randint(2, 7), rng.randint(2, 7)
        cost = [[rng.uniform(1, 100) for _ in range(m)] for _ in range(n)]
        from nexus.algorithms.assignment import hungarian

        assert (
            total_cost(cost, hungarian(cost)) <= total_cost(cost, greedy_assignment(cost)) + 1e-9
        )
    engine.run_to_completion()
    assert summarize(engine).resolved == len(engine.incidents)


def test_scn03_closures_never_driven_through():
    engine = build_scenario("closures", seed=2026).engine(make_strategy("v5"))
    closed_at: dict[tuple[int, int], list[tuple[float, float]]] = {}
    engine.run_to_completion()
    for entry in engine.log:
        if entry.kind == "closure":
            u, v = map(int, entry.ref.split("-"))
            closed_at.setdefault((u, v), []).append((entry.time_s, float("inf")))
    for entry in engine.log:
        if entry.kind == "reopen":
            u, v = map(int, entry.ref.split("-"))
            start, _ = closed_at[(u, v)][-1]
            closed_at[(u, v)][-1] = (start, entry.time_s)
    assert closed_at, "the scenario must close roads"
    for trip in engine.trips:
        for (a, b), (ta, tb) in zip(pairwise(trip.path), pairwise(trip.times), strict=True):
            for key in ((a, b), (b, a)):
                for start, end in closed_at.get(key, []):
                    entered_after_planning = ta >= trip.start_s
                    on_road_while_closed = ta < end and tb > start and ta >= start
                    if entered_after_planning and on_road_while_closed:
                        replaced = any(
                            t.unit_id == trip.unit_id and trip.start_s < t.start_s <= ta
                            for t in engine.trips
                        )
                        assert replaced, f"{trip.unit_id} drove {a}-{b} while closed"
    m = summarize(engine)
    assert m.resolved + m.unreachable == m.incidents


def test_scn04_shortage_critical_first_and_all_resolved():
    engine = build_scenario("shortage", seed=2026).engine(make_strategy("v5"))
    engine.run_to_completion()
    m = summarize(engine)
    assert m.resolved == m.incidents
    waits = {s: [] for s in Severity}
    for request in engine.requests.values():
        if request.dispatched_at is not None and request.primary:
            waits[request.severity].append(request.dispatched_at - request.reported_at)
    mean = {s: sum(w) / len(w) for s, w in waits.items() if w}
    assert mean[Severity.CRITICAL] < mean[Severity.LOW]


def test_scn05_large_network_within_budget():
    run = build_scenario("large", seed=2026)
    assert len(run.network) >= 5_000
    engine = run.engine(make_strategy("v5"))
    start = time.perf_counter()
    engine.run_to_completion()
    assert time.perf_counter() - start < LARGE_BUDGET_S
    assert summarize(engine).resolved == len(engine.incidents)


def test_scn06_repeated_events_stable_deterministic_and_no_leak():
    run = build_scenario("repeated", seed=2026)
    tracemalloc.start()
    engine = run.engine(make_strategy("v5"))
    engine.run_until(24 * 3600)
    day_one, _ = tracemalloc.get_traced_memory()
    per_incident_day_one = day_one / len(engine.incidents)
    engine.run_to_completion()
    end, _ = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert engine.events_processed > 10_000
    # Memory grows only with the history kept for replay, at a steady rate per incident.
    assert end / len(engine.incidents) < per_incident_day_one * 1.5
    again = run.engine(make_strategy("v5"))
    again.run_to_completion()
    assert summarize(again).as_dict() | {"compute_ms": 0} == summarize(engine).as_dict() | {
        "compute_ms": 0
    }
