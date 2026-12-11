"""BS-01 .. BS-03 and SIM-12: binary search and the congestion look-up that uses it."""

import pytest

from nexus.algorithms.search import floor_index, lower_bound
from nexus.domain.models import RoadClass
from nexus.domain.network import congestion_factor

TIMES = [0.0, 10.0, 20.0, 30.0]


def test_bs01_exact_match():
    assert lower_bound(TIMES, 20.0) == 2
    assert floor_index(TIMES, 20.0) == 2


def test_bs02_between_events():
    assert lower_bound(TIMES, 15.0) == 2  # insertion point
    assert floor_index(TIMES, 15.0) == 1  # event in force at t=15


def test_bs03_empty_list():
    assert lower_bound([], 5) == 0
    assert floor_index([], 5) == -1


@pytest.mark.parametrize(
    ("hour", "expected"),
    [(7.49, 1.2), (7.5, 1.8), (9.99, 1.8), (10.0, 1.3), (23.5, 1.1), (24.5, 1.0)],
)
def test_sim12_congestion_band_boundaries(hour, expected):
    assert congestion_factor(hour, RoadClass.ARTERIAL) == pytest.approx(expected)
