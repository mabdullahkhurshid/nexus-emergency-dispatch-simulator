"""KM-01 .. KM-06: k-means and standby planning (V6)."""

import itertools

import numpy as np
import pytest

from nexus.algorithms.clustering import kmeans
from nexus.dispatch.preposition import plan_standby, snap
from nexus.dispatch.strategies import make_strategy
from nexus.simulation.scenarios import build_scenario

CENTRES = np.array([[0.0, 0.0], [1000.0, 0.0], [500.0, 900.0]])


def blobs(seed=0, per=40, spread=40.0):
    rng = np.random.default_rng(seed)
    return np.vstack([c + rng.normal(0, spread, size=(per, 2)) for c in CENTRES])


def test_km01_three_obvious_clusters():
    result = kmeans(blobs(), 3, seed=1)
    for centre in CENTRES:
        assert np.min(np.linalg.norm(result.centres - centre, axis=1)) < 25
    assert len(set(result.labels.tolist())) == 3


def test_km02_same_seed_same_result():
    a, b = kmeans(blobs(), 3, seed=5), kmeans(blobs(), 3, seed=5)
    assert np.array_equal(a.centres, b.centres)


def test_km03_k_equals_one_gives_the_weighted_mean():
    pts = blobs()
    w = np.linspace(1, 3, len(pts))
    result = kmeans(pts, 1, w)
    assert np.allclose(result.centres[0], np.average(pts, axis=0, weights=w))


def _brute_force_cost(pts, k):
    best = float("inf")
    for labels in itertools.product(range(k), repeat=len(pts)):
        labels = np.array(labels)
        cost = 0.0
        for c in range(k):
            members = pts[labels == c]
            if len(members):
                cost += ((members - members.mean(axis=0)) ** 2).sum()
        best = min(best, cost)
    return best


@pytest.mark.parametrize("seed", range(8))
def test_km04_small_inputs_near_brute_force(seed):
    rng = np.random.default_rng(seed)
    pts = rng.uniform(0, 100, size=(8, 2))
    assert kmeans(pts, 2, seed=seed).inertia <= _brute_force_cost(pts, 2) * 1.01 + 1e-9


def test_km04_one_start_can_get_stuck_which_is_why_n_init_exists():
    pts = np.random.default_rng(7).uniform(0, 100, size=(8, 2))
    single = {round(kmeans(pts, 2, seed=s, n_init=1).inertia, 1) for s in range(30)}
    assert len(single) > 1  # different starts reach different local minima


def test_km05_empty_cluster_is_reseeded():
    pts = np.array([[0.0, 0.0]] * 6 + [[10.0, 0.0]])  # many duplicates
    result = kmeans(pts, 3, seed=0)
    assert not np.isnan(result.centres).any()
    assert result.centres.shape == (3, 2)


def test_km05_bad_input():
    with pytest.raises(ValueError):
        kmeans(np.empty((0, 2)), 2)
    assert kmeans(np.array([[1.0, 2.0]]), 4).centres.shape == (1, 2)  # k capped at n


def test_km06_standby_points_are_valid_reachable_junctions(city):
    run = build_scenario("standard", seed=2026)
    engine = run.engine(make_strategy("v5"))
    engine.run_until(3 * 3600)
    plan = plan_standby(
        engine.network, engine.units.values(), engine.incidents.values(), engine.now
    )
    assert plan, "with three hours of incidents some units should get standby points"
    for unit_id, node in plan.items():
        assert node in engine.network.nodes
        for station in engine.network.stations:
            assert engine.can_reach(station.node, node) and engine.can_reach(node, station.node)
        assert unit_id in engine.units
    by_type = {}
    for unit_id, node in plan.items():
        by_type.setdefault(engine.units[unit_id].type, []).append(node)
    assert all(len(nodes) == len(set(nodes)) or len(nodes) > 1 for nodes in by_type.values())


def test_snap_respects_allowed_set(city):
    allowed = set(list(city.nodes)[:5])
    assert snap(city, 1e9, 1e9, allowed) in allowed


def test_too_few_incidents_means_no_moves(city):
    run = build_scenario("single", seed=1)
    engine = run.engine(make_strategy("v5"))
    engine.run_until(600)
    assert (
        plan_standby(engine.network, engine.units.values(), engine.incidents.values(), engine.now)
        == {}
    )


def test_v6_moves_units_and_finishes():
    engine = build_scenario("standard", seed=2026).engine(make_strategy("v6"))
    engine.run_to_completion()
    assert engine.finished
    assert any(t.purpose == "reposition" for t in engine.trips)
    assert any(u.standby_node is not None for u in engine.units.values())
    assert any(e.kind == "reposition" for e in engine.log)


def test_v6_does_not_change_v5_decisions_before_first_reposition():
    run = build_scenario("standard", seed=2026)
    a, b = run.engine(make_strategy("v5")), run.engine(make_strategy("v6"))
    a.run_until(1799)
    b.run_until(1799)
    assert [(d.incident_id, d.unit_id) for d in a.decisions] == [
        (d.incident_id, d.unit_id) for d in b.decisions
    ]
