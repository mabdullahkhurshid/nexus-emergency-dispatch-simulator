"""HEAT-01 .. HEAT-03: incident density grid."""

import numpy as np
import pytest

from nexus.algorithms.density import density_grid

BOUNDS = (0.0, 0.0, 1000.0, 1000.0)


def test_heat01_total_is_preserved():
    rng = np.random.default_rng(1)
    points = [tuple(p) for p in rng.uniform(0, 1000, size=(300, 2))]
    grid = density_grid(points, BOUNDS, 20, 20)
    assert grid.sum() == pytest.approx(300, rel=1e-9)


def test_heat02_no_incidents():
    grid = density_grid([], BOUNDS, 10, 8)
    assert grid.shape == (8, 10) and not grid.any()


def test_heat03_peak_in_the_right_cell():
    grid = density_grid([(125.0, 875.0)], BOUNDS, 4, 4)  # north-west cell
    assert np.unravel_index(grid.argmax(), grid.shape) == (0, 0)
    raw = density_grid([(875.0, 125.0)], BOUNDS, 4, 4, smooth=False)  # south-east
    assert raw[3, 3] == 1 and raw.sum() == 1


def test_points_outside_are_clamped_and_bad_grid_rejected():
    assert density_grid([(-50.0, 2000.0)], BOUNDS, 5, 5, smooth=False)[0, 0] == 1
    with pytest.raises(ValueError):
        density_grid([], BOUNDS, 0, 5)
