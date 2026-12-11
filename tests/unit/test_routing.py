"""RT-01 .. RT-04, RT-07 .. RT-15: BFS, Dijkstra and A*."""

import random
from itertools import pairwise

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from nexus.algorithms import routing
from nexus.domain.city_sources import generate_synthetic_city
from nexus.domain.models import RoadClass
from nexus.domain.network import RoadNetwork
from nexus.errors import ValidationError


def test_rt01_dijkstra_known_answer(six_node):
    result = routing.dijkstra(six_node, 0, 5)
    assert result.found
    assert result.path == (0, 3, 4, 5)
    assert result.cost_s == pytest.approx(2100 / (60 / 3.6))


def test_rt02_astar_matches_dijkstra(six_node):
    assert routing.astar(six_node, 0, 5).cost_s == pytest.approx(
        routing.dijkstra(six_node, 0, 5).cost_s
    )


@pytest.mark.parametrize("fn", [routing.bfs, routing.dijkstra, routing.astar])
def test_rt03_start_equals_goal(six_node, fn):
    result = fn(six_node, 2, 2)
    assert result.path == (2,) and result.cost_s == 0


@pytest.mark.parametrize("fn", [routing.bfs, routing.dijkstra, routing.astar])
def test_rt04_unreachable_returns_no_route(six_node, fn):
    six_node.add_node(99, 5000, 5000)  # isolated junction
    result = fn(six_node, 0, 99)
    assert not result.found and result.path == ()


def _random_pairs(net, count, seed):
    rng = random.Random(seed)
    nodes = sorted(net.nodes)
    return [(rng.choice(nodes), rng.choice(nodes)) for _ in range(count)]


def test_rt07_astar_explores_no_more_than_dijkstra(city):
    total_d = total_a = 0
    for s, t in _random_pairs(city, 60, seed=1):
        total_d += routing.dijkstra(city, s, t).explored
        total_a += routing.astar(city, s, t).explored
    assert total_a <= total_d
    assert total_a < 0.8 * total_d  # and noticeably fewer on a city grid


def test_rt08_bfs_fewest_hops(six_node):
    assert len(routing.bfs(six_node, 0, 5).path) - 1 == 3


def test_rt09_route_avoids_closed_road(six_node):
    six_node.close_road(3, 4)
    result = routing.dijkstra(six_node, 0, 5)
    assert result.path == (0, 1, 2, 5)
    assert (3, 4) not in pairwise(result.path)


@settings(max_examples=25, deadline=None)
@given(seed=st.integers(0, 5000))
def test_rt10_rt11_path_valid_and_cost_consistent(city, seed):
    s, t = _random_pairs(city, 1, seed)[0]
    for fn in (routing.dijkstra, routing.astar, routing.bfs):
        result = fn(city, s, t)
        assert result.path[0] == s and result.path[-1] == t
        assert all(city.is_open(a, b) for a, b in pairwise(result.path))
        assert routing.path_cost(city, result.path) == pytest.approx(result.cost_s)


@pytest.mark.parametrize("name", ["BFS", "Dijkstra", "A*"])
def test_rt12_step_generator_equals_plain_function(city, name):
    plain = {"BFS": routing.bfs, "Dijkstra": routing.dijkstra, "A*": routing.astar}[name]
    for s, t in _random_pairs(city, 10, seed=3):
        steps = routing.ALGORITHMS[name](city, s, t, 0.0)
        count = 0
        while True:
            try:
                step = next(steps)
                count += 1
                assert step.explored == count
            except StopIteration as done:
                stepped = done.value
                break
        assert stepped == plain(city, s, t)


def test_rt13_negative_or_zero_length_rejected():
    net = RoadNetwork()
    net.add_node(0, 0, 0)
    net.add_node(1, 1, 0)
    with pytest.raises(ValidationError):
        net.add_road(0, 1, -5.0, RoadClass.LOCAL)
    with pytest.raises(ValidationError):
        net.add_road(0, 1, 0.0, RoadClass.LOCAL)


def test_rt14_heuristic_is_admissible(city):
    for goal in sorted(city.nodes)[::37]:
        true_times, _ = routing.travel_times_to(city, goal, depart_s=0.0)
        h = routing.straight_line_heuristic(city, goal)
        for node, t in true_times.items():
            assert h(node) <= t + 1e-9


def test_rt15_reroute_after_closure():
    net = generate_synthetic_city(11, grid_size=8)
    s, t = 0, 63
    first = routing.astar(net, s, t)
    a, b = first.path[2], first.path[3]  # close a road part-way along the route
    net.close_road(a, b)
    current = first.path[2]  # vehicle has reached junction a
    second = routing.astar(net, current, t)
    assert second.found
    assert (a, b) not in pairwise(second.path)
    assert routing.path_cost(net, first.path[2:]) <= second.cost_s + 1e-9


def test_travel_times_to_matches_pointwise_dijkstra(city):
    goal = 100
    times, next_hop = routing.travel_times_to(city, goal)
    for s in sorted(city.nodes)[::29]:
        assert times[s] == pytest.approx(routing.dijkstra(city, s, goal).cost_s)
        path = routing.path_via_next_hop(next_hop, s, goal)
        assert routing.path_cost(city, path) == pytest.approx(times[s])
