"""SIM-01 .. SIM-11: discrete-event simulation engine."""

import pytest

from nexus.algorithms import routing
from nexus.analytics.metrics import summarize
from nexus.dispatch.strategies import STRATEGIES, make_strategy
from nexus.domain.models import (
    IncidentStatus,
    RequestStatus,
    Severity,
    UnitStatus,
)
from nexus.simulation.engine import ScheduledClosure
from nexus.simulation.events import Event, EventKind, EventQueue
from nexus.simulation.scenarios import build_scenario

from .helpers import ambulance, engine, incident

ALL = sorted(STRATEGIES)


def test_sim01_events_in_time_order():
    q = EventQueue()
    for t in [50.0, 10.0, 30.0, 20.0]:
        q.schedule(Event(t, EventKind.UNIT_ARRIVED, f"u{t}"))
    assert [q.pop().time for _ in range(4)] == [10.0, 20.0, 30.0, 50.0]


def test_sim02_simultaneous_events_keep_scheduling_order():
    q = EventQueue()
    for name in "abc":
        q.schedule(Event(5.0, EventKind.INCIDENT_REPORTED, name))
    assert [q.pop().subject for _ in range(3)] == ["a", "b", "c"]


@pytest.mark.parametrize("key", ALL)
def test_sim03_same_seed_same_results(key):
    first = build_scenario("standard").engine(make_strategy(key))
    second = build_scenario("standard").engine(make_strategy(key))
    first.run_to_completion()
    second.run_to_completion()
    a, b = summarize(first).as_dict(), summarize(second).as_dict()
    a.pop("compute_ms"), b.pop("compute_ms")  # wall-clock time naturally differs
    assert a == b
    assert [d.reason for d in first.decisions] == [d.reason for d in second.decisions]


def test_sim04_clock_never_goes_backwards():
    eng = build_scenario("standard").engine(make_strategy("v1"))
    times = []
    eng.listeners.append(lambda entry: times.append(entry.time_s))
    eng.run_to_completion()
    assert times == sorted(times)


def test_sim05_sim06_lifecycles(six_node):
    eng = engine(six_node, make_strategy("v1"), [ambulance("A-01", 0)], [incident("I1", 5, 0.0)])
    unit, seen = eng.units["A-01"], []
    eng.listeners.append(lambda e: seen.append((e.kind, unit.status)))
    eng.run_to_completion()
    kinds = [k for k, _ in seen]
    assert kinds == ["incident", "dispatch", "arrived", "resolved"]
    inc = eng.incidents["I1"]
    req = inc.requests[0]
    assert inc.status is IncidentStatus.RESOLVED
    assert req.reported_at <= req.dispatched_at <= req.arrived_at <= req.completed_at
    assert inc.resolved_at == req.completed_at
    assert unit.status is UnitStatus.AVAILABLE and unit.current_node == 0


def test_sim07_reroute_when_road_closes_en_route(six_node):
    eng = engine(six_node, make_strategy("v1"), [ambulance("A-01", 0)], [incident("I1", 5, 0.0)])
    eng.run_until(1.0)  # dispatched along 0-3-4-5
    unit = eng.units["A-01"]
    assert unit.route == (0, 3, 4, 5)
    planned = unit.route_times[-1]
    eng.close_road(4, 5)  # block the last road
    assert (4, 5) not in set(zip(unit.route, unit.route[1:], strict=False))
    assert unit.route_times[-1] >= planned
    eng.run_to_completion()
    assert eng.incidents["I1"].status is IncidentStatus.RESOLVED
    assert any(e.kind == "reroute" for e in eng.log)


def test_sim08_only_route_closed_marks_unreachable(six_node):
    six_node.add_node(6, 1600, -1500)
    six_node.add_road(5, 6, 1000)  # 6 hangs off 5 by one road
    eng = engine(six_node, make_strategy("v1"), [ambulance("A-01", 0)])
    eng.close_road(5, 6)
    eng.run_until(10.0)
    inc = eng.add_incident(6, incident("x", 6, 0).type, Severity.CRITICAL)
    eng.run_until(20.0)
    assert inc.requests[0].status is RequestStatus.UNREACHABLE
    assert inc.status is IncidentStatus.UNREACHABLE
    assert "unreachable" in eng.decisions[-1].reason.lower()
    eng.reopen_road(5, 6)  # reopening gives it another chance
    eng.run_to_completion()
    assert inc.status is IncidentStatus.RESOLVED


def test_sim09_big_step_equals_many_small_steps():
    one = build_scenario("standard").engine(make_strategy("v1"))
    many = build_scenario("standard").engine(make_strategy("v1"))
    one.run_until(3 * 3600)
    for _ in range(3 * 3600 // 7):
        many.step(7.0)
    many.run_until(3 * 3600)
    assert [(e.time_s, e.text) for e in one.log] == [(e.time_s, e.text) for e in many.log]


def test_sim10_pause_and_resume_same_result():
    straight = build_scenario("closures").engine(make_strategy("v1"))
    paused = build_scenario("closures").engine(make_strategy("v1"))
    straight.run_to_completion()
    paused.run_until(3000)  # "pause" ...
    paused.run_to_completion()  # ... and resume
    assert [e.text for e in straight.log] == [e.text for e in paused.log]


def test_sim11_response_time_exact(six_node):
    eng = engine(six_node, make_strategy("v1"), [ambulance("A-01", 0)], [incident("I1", 5, 100.0)])
    eng.run_to_completion()
    expected = routing.dijkstra(six_node, 0, 5).cost_s  # free-flow at 3 am
    assert eng.incidents["I1"].response_time_s == pytest.approx(expected)


def test_scheduled_closure_and_reopen(six_node):
    closures = [ScheduledClosure(10.0, 3, 4, reopen_s=20.0)]
    eng = engine(six_node, make_strategy("v1"), [ambulance("A-01", 0)], closures=closures)
    eng.run_until(15.0)
    assert not six_node.is_open(3, 4)
    eng.run_until(25.0)
    assert six_node.is_open(3, 4)
