"""Minimum-cost assignment: the Hungarian algorithm and a greedy baseline.

Problem: given an ``n x m`` cost matrix (requests x units), choose at most one
unit per request and one request per unit so the total cost is minimal.

``hungarian`` is the Kuhn-Munkres method (Kuhn, 1955; Munkres, 1957) in its
O(n^2 m) "shortest augmenting path with potentials" form (Cormen et al., 2022,
ch. 25). It keeps a price ``u[i]`` for every row and ``v[j]`` for every column
such that ``cost[i][j] - u[i] - v[j] >= 0``; zero-reduced-cost cells form the
current matching, which is grown one row at a time along the cheapest path.

``greedy_assignment`` - give each row in turn its cheapest free column - is
the baseline it is compared against (HG-11, experiment E3).
"""

from __future__ import annotations

from collections.abc import Sequence

from nexus import config

Matrix = Sequence[Sequence[float]]


def hungarian(cost: Matrix) -> list[tuple[int, int]]:
    """Return the optimal ``(row, column)`` pairs for a rectangular cost matrix.

    If there are more rows than columns, only ``m`` rows can be matched; the
    matrix is transposed so the algorithm always runs with ``rows <= columns``.
    Pairs are returned sorted by row. Complexity O(n^2 m).
    """
    n = len(cost)
    if n == 0:
        return []
    m = len(cost[0])
    if m == 0:
        return []
    if n > m:
        transposed = [[cost[i][j] for i in range(n)] for j in range(m)]
        return sorted((row, col) for col, row in hungarian(transposed))

    inf = float("inf")
    u = [0.0] * (n + 1)  # row potentials (1-based; index 0 is a sentinel)
    v = [0.0] * (m + 1)  # column potentials
    match = [0] * (m + 1)  # match[j] = row matched to column j (0 = free)
    way = [0] * (m + 1)  # previous column on the augmenting path

    for i in range(1, n + 1):
        match[0] = i
        j0 = 0
        min_slack = [inf] * (m + 1)
        used = [False] * (m + 1)
        while True:  # grow a shortest augmenting path
            used[j0] = True
            i0 = match[j0]
            delta, j1 = inf, 0
            row = cost[i0 - 1]
            for j in range(1, m + 1):
                if not used[j]:
                    reduced = row[j - 1] - u[i0] - v[j]
                    if reduced < min_slack[j]:
                        min_slack[j] = reduced
                        way[j] = j0
                    if min_slack[j] < delta:
                        delta, j1 = min_slack[j], j
            for j in range(m + 1):  # update potentials
                if used[j]:
                    u[match[j]] += delta
                    v[j] -= delta
                else:
                    min_slack[j] -= delta
            j0 = j1
            if match[j0] == 0:  # reached a free column
                break
        while True:  # flip the path: augment the matching
            j1 = way[j0]
            match[j0] = match[j1]
            j0 = j1
            if j0 == 0:
                break

    return sorted((match[j] - 1, j - 1) for j in range(1, m + 1) if match[j] != 0)


def greedy_assignment(cost: Matrix, ineligible: float | None = None) -> list[tuple[int, int]]:
    """Give each row, in order, its cheapest still-free column (baseline).

    Cells whose cost is ``>= ineligible`` are never chosen, so a row with no
    eligible free column stays unassigned instead of wasting a column.
    """
    taken: set[int] = set()
    pairs = []
    for i, row in enumerate(cost):
        free = [
            j
            for j in range(len(row))
            if j not in taken and (ineligible is None or row[j] < ineligible)
        ]
        if not free:
            continue
        best = min(free, key=lambda j: (row[j], j))
        taken.add(best)
        pairs.append((i, best))
    return pairs


def total_cost(cost: Matrix, pairs: Sequence[tuple[int, int]]) -> float:
    """Sum the cost of the chosen pairs."""
    return sum(cost[i][j] for i, j in pairs)


def solve_with_unserved(
    cost: Matrix,
    unserved_cost: Sequence[float],
    ineligible: float = config.INELIGIBLE_COST,
) -> dict[int, int | None]:
    """Assign rows to columns, allowing a row to stay unserved at a price.

    One dummy column per row is appended; choosing row ``i``'s dummy costs
    ``unserved_cost[i]``. This handles "fewer units than requests": the rows
    that are cheapest to leave waiting (the least severe) are the ones left
    out (HG-04). Pairs whose cost reaches ``ineligible`` are never used (HG-05,
    HG-06). Returns ``{row: column or None}``.
    """
    n = len(cost)
    if n == 0:
        return {}
    m = len(cost[0]) if cost[0] is not None else 0
    big = ineligible * 10
    padded = [
        list(cost[i]) + [unserved_cost[i] if k == i else big for k in range(n)] for i in range(n)
    ]
    result: dict[int, int | None] = dict.fromkeys(range(n))
    for i, j in hungarian(padded):
        if j < m and cost[i][j] < ineligible:
            result[i] = j
    return result
