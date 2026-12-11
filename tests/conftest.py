"""Shared test fixtures."""

import pytest

from nexus.domain.city_sources import generate_synthetic_city
from nexus.domain.models import RoadClass, StationType
from nexus.domain.network import RoadNetwork


@pytest.fixture(scope="session")
def city() -> RoadNetwork:
    """A standard 16x16 synthetic city (read-only - do not modify in tests)."""
    return generate_synthetic_city(seed=42)


@pytest.fixture
def fresh_city() -> RoadNetwork:
    """A small synthetic city each test may modify."""
    return generate_synthetic_city(seed=7, grid_size=8)


@pytest.fixture
def six_node() -> RoadNetwork:
    r"""Hand-built graph with a known answer (free-flow, start hour 3 am = no congestion).

        0 --1000-- 1 --1000-- 2
        |                     |
       500                  3000 (local)
        |                     |
        3 --800-- 4 --800---- 5

    All roads are arterial (60 km/h = 16.667 m/s) except 2-5 which is local.
    Quickest 0 -> 5: 0-3-4-5 = 2100 m arterial = 126 s.
    Fewest hops 0 -> 5: 0-1-2-5 or 0-3-4-5 (both 3 hops).
    """
    net = RoadNetwork("six", start_hour=3.0)
    coords = {0: (0, 0), 1: (1000, 0), 2: (2000, 0), 3: (0, -500), 4: (800, -500), 5: (1600, -500)}
    for n, (x, y) in coords.items():
        net.add_node(n, x, y)
    net.add_road(0, 1, 1000, RoadClass.ARTERIAL)
    net.add_road(1, 2, 1000, RoadClass.ARTERIAL)
    net.add_road(2, 5, 3000, RoadClass.LOCAL)
    net.add_road(0, 3, 500, RoadClass.ARTERIAL)
    net.add_road(3, 4, 800, RoadClass.ARTERIAL)
    net.add_road(4, 5, 800, RoadClass.ARTERIAL)
    net.add_station("H1", "Hospital", StationType.HOSPITAL, 0)
    return net
