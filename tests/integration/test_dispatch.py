"""DS-01 .. DS-10 and EX-01 .. EX-04: dispatch strategies and explanations."""

import pytest

from nexus.dispatch.strategies import STRATEGIES, make_strategy
from nexus.domain.models import IncidentType, RequestStatus, Severity, UnitStatus, UnitType
from nexus.simulation.scenarios import build_scenario

from .helpers import ambulance, engine, incident, unit

ALL = sorted(STRATEGIES)


def test_ds01_fifo_serves_in_arrival_order(six_node):
    units = [ambulance("A-01", 0)]
    incs = [
        incident("I1", 5, 0.0, severity=Severity.LOW),
        incident("I2", 4, 0.0, severity=Severity.CRITICAL),
    ]
    eng = engine(six_node, make_strategy("v1"), units, incs)
    eng.run_until(1.0)
    assert eng.requests["I1/ambulance"].status is RequestStatus.ASSIGNED
    assert eng.requests["I2/ambulance"].status is RequestStatus.QUEUED


@pytest.mark.parametrize("key", [k for k in ALL if k != "v1"])
def test_ds02_priority_strategies_serve_critical_first(six_node, key):
    units = [ambulance("A-01", 0)]
    incs = [
        incident("I1", 5, 0.0, severity=Severity.LOW),
        incident("I2", 4, 0.0, severity=Severity.CRITICAL),
    ]
    eng = engine(six_node, make_strategy(key), units, incs)
    eng.run_until(1.0)
    assert eng.requests["I2/ambulance"].status is RequestStatus.ASSIGNED
    assert eng.requests["I1/ambulance"].status is RequestStatus.QUEUED


@pytest.mark.parametrize("key", ALL)
def test_ds03_unit_types_match(key):
    eng = build_scenario("standard").engine(make_strategy(key))
    eng.run_to_completion()
    for request in eng.requests.values():
        assert eng.units[request.assigned_unit].type == request.unit_type


@pytest.mark.parametrize("key", ALL)
def test_ds04_busy_units_never_assigned(six_node, key):
    units = [ambulance("A-01", 0)]
    incs = [incident("I1", 5, 0.0), incident("I2", 2, 10.0)]
    eng = engine(six_node, make_strategy(key), units, incs)
    eng.run_until(11.0)
    assert eng.requests["I2/ambulance"].status is RequestStatus.QUEUED  # A-01 is busy


@pytest.mark.parametrize("key", ALL)
def test_ds05_fire_gets_engine_and_ambulance(six_node, key):
    units = [ambulance("A-01", 0), unit("F-01", UnitType.FIRE_ENGINE, 2)]
    eng = engine(six_node, make_strategy(key), units, [incident("I1", 5, 0.0, IncidentType.FIRE)])
    eng.run_until(1.0)
    assigned = {r.assigned_unit for r in eng.incidents["I1"].requests}
    assert assigned == {"A-01", "F-01"}


@pytest.mark.parametrize("key", ALL)
def test_ds06_unit_available_again_after_job(six_node, key):
    eng = engine(six_node, make_strategy(key), [ambulance("A-01", 0)], [incident("I1", 5, 0.0)])
    eng.run_to_completion()
    assert eng.units["A-01"].status is UnitStatus.AVAILABLE


@pytest.mark.parametrize("key", ALL)
@pytest.mark.parametrize("scenario", ["standard", "shortage", "closures", "simultaneous"])
def test_ds07_no_unit_on_two_incidents_at_once(key, scenario):
    eng = build_scenario(scenario).engine(make_strategy(key))
    eng.run_to_completion()
    by_unit: dict[str, list[tuple[float, float]]] = {}
    for r in eng.requests.values():
        if r.assigned_unit and r.completed_at is not None:
            by_unit.setdefault(r.assigned_unit, []).append((r.dispatched_at, r.completed_at))
    for spans in by_unit.values():
        spans.sort()
        for (_, end), (start, _) in zip(spans, spans[1:], strict=False):
            assert start >= end - 1e-9


@pytest.mark.parametrize("key", ALL)
def test_ds08_queued_until_a_unit_is_free(six_node, key):
    incs = [incident("I1", 5, 0.0, service=300.0), incident("I2", 2, 5.0, service=300.0)]
    eng = engine(six_node, make_strategy(key), [ambulance("A-01", 0)], incs)
    eng.run_to_completion()
    first, second = eng.requests["I1/ambulance"], eng.requests["I2/ambulance"]
    assert second.dispatched_at >= first.completed_at
    assert eng.incidents["I2"].status.value == "resolved"


@pytest.mark.parametrize("key", ALL)
def test_ds10_every_strategy_runs_through_shared_interface(key):
    eng = build_scenario("standard").engine(make_strategy(key))
    eng.run_to_completion()
    assert eng.finished
    assert all(i.status.value == "resolved" for i in eng.incidents.values())


# ------------------------------------------------------------------ explanations


def test_ex01_explanation_names_unit_eta_and_runner_up(six_node):
    units = [ambulance("A-01", 4), ambulance("A-02", 0)]
    eng = engine(six_node, make_strategy("v1"), units, [incident("I1", 5, 0.0)])
    eng.run_until(1.0)
    decision = eng.latest_decision("I1")[-1]
    assert decision.unit_id == "A-01" and decision.runner_up_id == "A-02"
    assert "A-01" in decision.reason and "A-02" in decision.reason and "min" in decision.reason


def test_ex03_waiting_explained(six_node):
    incs = [incident("I1", 5, 0.0), incident("I2", 2, 1.0)]
    eng = engine(six_node, make_strategy("v1"), [ambulance("A-01", 0)], incs)
    eng.run_until(2.0)
    reason = eng.latest_decision("I2")[-1].reason
    assert "No ambulance is available" in reason and "position 1" in reason


def test_ex04_eta_in_explanation_matches_estimate(six_node):
    eng = engine(six_node, make_strategy("v1"), [ambulance("A-01", 0)], [incident("I1", 5, 0.0)])
    eng.run_until(1.0)
    decision = eng.latest_decision("I1")[-1]
    assert f"{decision.eta_s / 60:.1f} min" in decision.reason
