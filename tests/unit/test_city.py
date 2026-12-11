"""CITY-01 .. CITY-10: road network and synthetic city generator."""

import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from nexus import config
from nexus.algorithms.routing import reachable_from
from nexus.domain.city_sources import generate_synthetic_city, is_strongly_connected
from nexus.domain.models import RoadClass, StationType
from nexus.domain.network import congestion_factor
from nexus.errors import UnknownRoadError


def _signature(net):
    nodes = sorted((n.id, round(n.x, 6), round(n.y, 6)) for n in net.nodes.values())
    roads = sorted((r.u, r.v, round(r.length_m, 6), r.road_class.value) for r in net.roads())
    stations = sorted((s.id, s.node) for s in net.stations)
    return nodes, roads, stations


def test_city01_same_seed_same_city():
    assert _signature(generate_synthetic_city(5)) == _signature(generate_synthetic_city(5))


def test_city02_different_seed_different_city():
    assert _signature(generate_synthetic_city(5)) != _signature(generate_synthetic_city(6))


@settings(max_examples=15, deadline=None)
@given(seed=st.integers(0, 10_000), size=st.integers(4, 12))
def test_city03_every_station_reaches_every_node(seed, size):
    net = generate_synthetic_city(seed, grid_size=size)
    assert is_strongly_connected(net)
    for station in net.stations:
        assert len(reachable_from(net, station.node)) == len(net)


def test_city04_edge_attributes_valid(city):
    for road in city.roads():
        assert road.length_m > 0
        straight = city.distance(road.u, road.v)
        assert road.length_m >= straight - 1e-9  # never shorter than the straight line
        # compare with a tolerance: 60/3.6*3.6 is 60.00000000000001 in binary floating point
        speed_kmh = road.road_class.speed_mps * 3.6
        assert any(speed_kmh == pytest.approx(v) for v in config.ROAD_SPEED_KMH.values())


def test_city05_travel_time_formula(six_node):
    road = six_node.road(0, 1)
    # start hour 3 am -> no congestion: 1000 m at 60 km/h = 60 s
    assert six_node.travel_time(road, 0.0) == pytest.approx(60.0)
    # 08:00 (morning peak, 1.8 for arterial): 5 hours after 3 am
    assert six_node.travel_time(road, 5 * 3600) == pytest.approx(60.0 * 1.8)


def test_city06_close_and_reopen(fresh_city):
    u, v = next((r.u, r.v) for r in fresh_city.roads())
    assert fresh_city.is_open(u, v)
    fresh_city.close_road(u, v)
    assert not fresh_city.is_open(u, v) and not fresh_city.is_open(v, u)
    assert v not in dict(fresh_city.neighbours(u))
    fresh_city.reopen_road(u, v)
    assert fresh_city.is_open(u, v) and fresh_city.is_open(v, u)


def test_city07_close_unknown_road_raises(fresh_city):
    with pytest.raises(UnknownRoadError):
        fresh_city.close_road(0, 10_000)


@given(hour=st.floats(0, 48, allow_nan=False), cls=st.sampled_from(list(RoadClass)))
def test_city08_congestion_never_below_one(hour, cls):
    assert congestion_factor(hour, cls) >= 1.0


def test_city09_stations_valid(city):
    kinds = {s.type for s in city.stations}
    assert kinds == set(StationType)
    assert all(s.node in city.nodes for s in city.stations)
    assert len({s.id for s in city.stations}) == len(city.stations)


@settings(max_examples=50)
@given(x=st.floats(-1000, 7000), y=st.floats(-1000, 7000))
def test_city10_nearest_node_matches_brute_force(city, x, y):
    best = min(city.nodes.values(), key=lambda n: math.hypot(n.x - x, n.y - y))
    found = city.nodes[city.nearest_node(x, y)]
    assert math.hypot(found.x - x, found.y - y) == pytest.approx(
        math.hypot(best.x - x, best.y - y)
    )


def test_sector_numbers_cover_1_to_16(city):
    sectors = {city.sector_of(n) for n in city.nodes}
    assert sectors == set(range(1, 17))
