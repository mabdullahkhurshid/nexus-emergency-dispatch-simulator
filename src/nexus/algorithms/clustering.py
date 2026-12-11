"""Weighted k-means clustering (k-means++ start, Lloyd iterations), NumPy.

Used by V6 to find where incidents concentrate, so idle units can wait there.

* **k-means++** chooses starting centres far apart (each new centre is picked
  with probability proportional to its squared distance from the nearest
  existing one), which avoids most bad local minima.
* **Lloyd's algorithm** then alternates two steps until nothing moves:
  assign every point to its nearest centre, and move each centre to the
  (weighted) mean of its points. Each step can only lower the total cost,
  so it always stops.
* Lloyd's algorithm only reaches a *local* minimum, so the whole thing is
  run ``n_init`` times from different starts and the cheapest result kept
  (found by the brute-force comparison test, KM-04).
* An **empty cluster** (no points nearest to it) is re-seeded at the point
  that is currently worst served, rather than left as a NaN centre (KM-05).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class KMeansResult:
    """Centres (k x 2), the cluster of each point, and the weighted cost."""

    centres: np.ndarray
    labels: np.ndarray
    inertia: float
    iterations: int


def _sq_distances(points: np.ndarray, centres: np.ndarray) -> np.ndarray:
    """Squared distance from every point to every centre (n x k), vectorised."""
    diff = points[:, None, :] - centres[None, :, :]
    return np.asarray(np.einsum("nkd,nkd->nk", diff, diff))


def kmeans(
    points: np.ndarray,
    k: int,
    weights: np.ndarray | None = None,
    seed: int = 0,
    max_iter: int = 100,
    n_init: int = 10,
) -> KMeansResult:
    """Cluster ``points`` (n x 2) into ``k`` groups, minimising weighted squared distance.

    Runs ``n_init`` independent starts and returns the one with the lowest cost.
    """
    runs = [_kmeans_once(points, k, weights, seed + i, max_iter) for i in range(max(1, n_init))]
    return min(runs, key=lambda r: r.inertia)


def _kmeans_once(
    points: np.ndarray, k: int, weights: np.ndarray | None, seed: int, max_iter: int
) -> KMeansResult:
    pts = np.asarray(points, dtype=float)
    n = len(pts)
    if k < 1 or n == 0:
        raise ValueError("k-means needs k >= 1 and at least one point")
    k = min(k, n)
    w = np.ones(n) if weights is None else np.asarray(weights, dtype=float)
    rng = np.random.default_rng(seed)

    # k-means++ initialisation
    centres = np.empty((k, pts.shape[1]))
    centres[0] = pts[rng.choice(n, p=w / w.sum())]
    closest = _sq_distances(pts, centres[:1])[:, 0]
    for c in range(1, k):
        score = w * closest
        total = score.sum()
        index = rng.choice(n, p=score / total) if total > 0 else rng.integers(n)
        centres[c] = pts[index]
        closest = np.minimum(closest, _sq_distances(pts, centres[c : c + 1])[:, 0])

    labels = np.zeros(n, dtype=int)
    iterations = 0
    for iterations in range(1, max_iter + 1):
        d2 = _sq_distances(pts, centres)
        new_labels = d2.argmin(axis=1)
        moved = iterations == 1 or not np.array_equal(new_labels, labels)
        labels = new_labels
        for c in range(k):
            members = labels == c
            if members.any():
                centres[c] = np.average(pts[members], axis=0, weights=w[members])
            else:  # empty cluster: restart it at the worst-served point
                worst = int((w * d2[np.arange(n), labels]).argmax())
                centres[c] = pts[worst]
                labels[worst] = c
                moved = True
        if not moved:
            break
    d2 = _sq_distances(pts, centres)
    inertia = float((w * d2[np.arange(n), labels]).sum())
    return KMeansResult(centres, labels, inertia, iterations)
