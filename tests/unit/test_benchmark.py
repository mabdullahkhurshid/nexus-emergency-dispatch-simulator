"""Measurement helpers, the experiment functions and RoadNetwork.copy."""

import math

from nexus.analytics import benchmark
from nexus.analytics.memory import measure


def test_measure_returns_result_time_and_memory():
    m = measure(lambda: [0] * 100_000, repeat=2)
    assert len(m.result) == 100_000
    assert m.seconds >= 0
    assert m.peak_bytes >= 100_000 * 8  # a list of 100k pointers


def test_measure_without_memory_tracing():
    m = measure(lambda: 1, repeat=1, trace_memory=False)
    assert m.result == 1 and m.peak_bytes == 0


def test_copy_is_independent(city):
    twin = city.copy()
    road = next(iter(city.roads()))
    twin.close_road(road.u, road.v)
    assert not city.closed_roads and twin.closed_roads
    assert len(twin) == len(city) and twin.road_count == city.road_count
    assert twin.stations == city.stations


def test_far_pairs_are_far_and_reproducible(city):
    pairs = benchmark.far_pairs(city, 5, seed=3)
    assert pairs == benchmark.far_pairs(city, 5, seed=3)
    min_x, min_y, max_x, max_y = city.bounds()
    span = math.hypot(max_x - min_x, max_y - min_y)
    assert all(city.distance(s, t) >= span / 3 for s, t in pairs)


def test_compare_routing_dijkstra_and_astar_agree(city):
    s, t = benchmark.far_pairs(city, 1, seed=1)[0]
    rows = {r["algorithm"]: r for r in benchmark.compare_routing(city, s, t, repeat=1)}
    assert set(rows) == {"BFS", "Dijkstra", "A*"}
    assert math.isclose(rows["Dijkstra"]["cost_min"], rows["A*"]["cost_min"])
    assert rows["A*"]["explored"] <= rows["Dijkstra"]["explored"]
    assert rows["BFS"]["cost_min"] >= rows["Dijkstra"]["cost_min"] - 1e-9


def test_routing_experiment_summary():
    calls = []
    rows = benchmark.routing_experiment(
        sizes=(8,), pairs_per_size=2, progress=lambda d, t: calls.append((d, t))
    )
    assert len(rows) == 6 and calls[-1] == (2, 2)
    summary = benchmark.summarise_routing(rows)
    assert {r["algorithm"] for r in summary} == {"BFS", "Dijkstra", "A*"}


def test_queue_experiment_rows():
    rows = benchmark.queue_experiment(sizes=(50,))
    assert {r["structure"] for r in rows} == {"binary heap", "sorted list"}


def test_hungarian_experiment_matches_scipy():
    rows = benchmark.hungarian_experiment(sizes=(3, 12))
    assert all(r["same_total"] for r in rows)


def test_strategy_and_aging_experiments_are_small_and_complete():
    rows = benchmark.strategy_experiment(
        scenarios=("single",), strategies=("v1", "v5"), seeds=(1,)
    )
    summary = benchmark.summarise_strategies(rows)
    assert {r["strategy"] for r in summary} == {"v1", "v5"}
    aging = benchmark.aging_experiment(thresholds=(None, 600.0), seeds=(1,), scenario="single")
    assert [r["aging_s"] for r in aging] == [0, 600.0]


def test_write_csv(tmp_path):
    path = benchmark.write_csv([{"a": 1, "b": 2}], tmp_path / "out" / "x.csv")
    assert path.read_text(encoding="utf-8").splitlines() == ["a,b", "1,2"]
    empty = benchmark.write_csv([], tmp_path / "e.csv")
    assert empty.read_text(encoding="utf-8") == ""
