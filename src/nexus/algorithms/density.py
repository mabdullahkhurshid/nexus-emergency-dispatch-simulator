"""Incident density grid for the heat-map (NumPy, vectorised).

Points are counted into a grid of cells (a 2-D histogram), then smoothed with
a small binomial kernel so that one incident shows as a soft spot rather than
a single hard square. Rows run north to south, as images do.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

KERNEL = np.array([1.0, 4.0, 6.0, 4.0, 1.0])
KERNEL /= KERNEL.sum()  # weights sum to 1, so smoothing keeps the total


def density_grid(
    points: Sequence[tuple[float, float]],
    bounds: tuple[float, float, float, float],
    cols: int = 48,
    rows: int = 48,
    smooth: bool = True,
) -> np.ndarray:
    """Return a ``rows x cols`` array of (smoothed) incident counts."""
    if cols < 1 or rows < 1:
        raise ValueError("grid must have at least one cell")
    min_x, min_y, max_x, max_y = bounds
    grid = np.zeros((rows, cols))
    if len(points) == 0:
        return grid
    xy = np.asarray(points, dtype=float)
    width = max(max_x - min_x, 1e-9)
    height = max(max_y - min_y, 1e-9)
    c = np.clip(((xy[:, 0] - min_x) / width * cols).astype(int), 0, cols - 1)
    r = np.clip(((max_y - xy[:, 1]) / height * rows).astype(int), 0, rows - 1)  # north on top
    np.add.at(grid, (r, c), 1.0)
    if smooth:
        grid = _smooth(grid)
    return grid


def _smooth(grid: np.ndarray) -> np.ndarray:
    """Separable 5-tap blur; edges are reflected so no incident is lost off the map."""
    pad = len(KERNEL) // 2
    padded = np.pad(grid, pad, mode="symmetric")
    rows = sum(KERNEL[k] * padded[:, k : k + grid.shape[1]] for k in range(len(KERNEL)))
    out = sum(KERNEL[k] * rows[k : k + grid.shape[0], :] for k in range(len(KERNEL)))
    return np.asarray(out)
