"""Differential tests: our algorithms vs trusted reference libraries.

RT-05 Dijkstra vs NetworkX · RT-06 A* vs Dijkstra · RT-08 BFS vs NetworkX hops ·
BS-04 binary search vs bisect.  (HG-02 Hungarian vs SciPy lives in test_assignment.)
"""

import bisect
import random

import networkx as nx
import pytest
from hypothesis import given
from hypothesis import strategies as st

from nexus.algorithms import routing
from nexus.algorithms.search import lower_bound, upper_bound
from nexus.domain.models import RoadClass
from nexus.domain.network import RoadNetwork


def random_graph(seed: int, n: int = 40) -> RoadNetwork:
    """Random geometric directed graph with some one-way streets."""
    rng = random.Random(seed)
    net = RoadNetwork(f"random-{seed}", start_hour=rng.uniform(0, 24))
    for i in range(n):
        net.add_node(i, rng.uniform(0, 3000), rng.uniform(0, 3000))
    for i in range(n):
        for j in rng.sample(range(n), 3):
            if i != j and not net.has_road(i, j):
                length = net.distance(i, j) * rng.uniform(1.0, 1.3) + 1.0
                net.add_road(i, j, length, rng.choice(list(RoadClass)), oneway=rng.random() < 0.3)
    return net


def to_networkx(net: RoadNetwork) -> nx.DiGraph:
    g = nx.DiGraph()
    g.add_nodes_from(net.nodes)
    for road in net.roads():
        if net.is_open(road.u, road.v):
            g.add_edge(road.u, road.v, weight=net.travel_time(road, 0.0))
    return g


GRAPH_SEEDS = range(200)


@pytest.mark.parametrize("seed", GRAPH_SEEDS)
def test_rt05_rt06_rt08_against_networkx(seed):
    net = random_graph(seed)
    g = to_networkx(net)
    rng = random.Random(seed)
    s, t = rng.randrange(40), rng.randrange(40)
    ours_d = routing.dijkstra(net, s, t)
    ours_a = routing.astar(net, s, t)
    ours_b = routing.bfs(net, s, t)
    if nx.has_path(g, s, t):
        ref = nx.dijkstra_path_length(g, s, t)
        assert ours_d.cost_s == pytest.approx(ref)
        assert ours_a.cost_s == pytest.approx(ref)
        assert len(ours_b.path) - 1 == nx.shortest_path_length(g, s, t)  # unweighted hops
    else:
        assert not ours_d.found and not ours_a.found and not ours_b.found


@given(st.lists(st.integers(-50, 50)).map(sorted), st.integers(-60, 60))
def test_bs04_matches_bisect(items, target):
    assert lower_bound(items, target) == bisect.bisect_left(items, target)
    assert upper_bound(items, target) == bisect.bisect_right(items, target)
