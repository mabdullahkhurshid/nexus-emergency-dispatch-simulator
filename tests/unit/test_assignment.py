"""HG-01 .. HG-11: Hungarian algorithm (incl. differential test against SciPy)."""

import random

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy.optimize import linear_sum_assignment

from nexus.algorithms.assignment import (
    greedy_assignment,
    hungarian,
    solve_with_unserved,
    total_cost,
)

BIG = 1e9


def test_hg01_known_3x3():
    cost = [[4, 1, 3], [2, 0, 5], [3, 2, 2]]
    pairs = hungarian(cost)
    assert total_cost(cost, pairs) == 5  # (0,1)=1 + (1,0)=2 + (2,2)=2
    assert pairs == [(0, 1), (1, 0), (2, 2)]


@pytest.mark.parametrize("seed", range(500))
def test_hg02_matches_scipy(seed):
    rng = random.Random(seed)
    n, m = rng.randint(1, 9), rng.randint(1, 9)
    cost = [[rng.uniform(0, 100) for _ in range(m)] for _ in range(n)]
    rows, cols = linear_sum_assignment(np.array(cost))
    reference = float(np.array(cost)[rows, cols].sum())
    assert total_cost(cost, hungarian(cost)) == pytest.approx(reference)


def test_hg03_more_columns_than_rows():
    cost = [[5, 1, 9, 4], [2, 8, 3, 7]]
    pairs = hungarian(cost)
    assert sorted(i for i, _ in pairs) == [0, 1]
    assert len({j for _, j in pairs}) == 2


def test_hg04_fewer_units_than_requests_serves_most_severe():
    # 3 requests (weights 8, 1, 4) but only one unit; same travel time for all
    eta = 300.0
    weights = [8.0, 1.0, 4.0]
    cost = [[w * eta] for w in weights]
    unserved = [w * 3600 for w in weights]
    plan = solve_with_unserved(cost, unserved, ineligible=BIG)
    assert plan == {0: 0, 1: None, 2: None}  # the critical request (weight 8) gets the unit


def test_hg05_ineligible_pairs_avoided():
    cost = [[BIG, 10.0], [5.0, BIG]]
    plan = solve_with_unserved(cost, [1e6, 1e6], ineligible=BIG)
    assert plan == {0: 1, 1: 0}


def test_hg06_row_with_no_eligible_unit_left_unassigned():
    cost = [[BIG, BIG], [3.0, 4.0]]
    plan = solve_with_unserved(cost, [1e6, 1e6], ineligible=BIG)
    assert plan[0] is None and plan[1] == 0


@settings(max_examples=200)
@given(
    st.integers(1, 7).flatmap(
        lambda n: st.lists(
            st.lists(st.floats(0, 1000, allow_nan=False), min_size=n, max_size=n),
            min_size=1,
            max_size=7,
        )
    )
)
def test_hg07_no_column_used_twice(cost):
    pairs = hungarian(cost)
    assert len({j for _, j in pairs}) == len(pairs)
    assert len({i for i, _ in pairs}) == len(pairs)
    assert len(pairs) == min(len(cost), len(cost[0]))


def test_hg08_one_by_one():
    assert hungarian([[7.0]]) == [(0, 0)]


def test_hg09_empty():
    assert hungarian([]) == []
    assert solve_with_unserved([], []) == {}


def test_hg10_ties_deterministic():
    cost = [[1, 1, 1], [1, 1, 1], [1, 1, 1]]
    assert hungarian(cost) == hungarian(cost)


@settings(max_examples=200)
@given(
    st.integers(1, 6).flatmap(
        lambda n: st.lists(
            st.lists(st.floats(0, 1000, allow_nan=False), min_size=n, max_size=n),
            min_size=n,
            max_size=n,
        )
    )
)
def test_hg11_never_worse_than_greedy(cost):
    assert total_cost(cost, hungarian(cost)) <= total_cost(cost, greedy_assignment(cost)) + 1e-6


def test_greedy_skips_ineligible():
    cost = [[BIG, 1.0], [2.0, BIG]]
    assert greedy_assignment(cost, ineligible=BIG) == [(0, 1), (1, 0)]
