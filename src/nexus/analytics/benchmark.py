"""Controlled experiments E1-E7 (headless; used by the Lab and benchmarks/).

Each function returns a list of plain dictionaries (one per measurement) so the
results can be shown in a table, charted, written to CSV or stored in SQLite.
A ``progress(done, total)`` callback lets the GUI show a progress bar.
"""

from __future__ import annotations

import csv
import math
import platform
import random
import statistics
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from typing import Any

from nexus.algorithms import routing
from nexus.algorithms.assignment import hungarian
from nexus.algorithms.priority_queue import BinaryHeap, SortedListQueue
from nexus.analytics.memory import measure
from nexus.analytics.metrics import summarize
from nexus.dispatch.strategies import STRATEGIES, HungarianDispatch, make_strategy
from nexus.domain.city_sources import generate_synthetic_city
from nexus.domain.network import RoadNetwork
from nexus.simulation.scenarios import build_scenario

Row = dict[str, Any]
Progress = Callable[[int, int], None]


def _noop(_done: int, _total: int) -> None:
    pass


def environment() -> Row:
    """Describe the machine, so results can be reproduced and compared fairly."""
    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "processor": platform.processor() or platform.machine(),
    }


def far_pairs(network: RoadNetwork, count: int, seed: int) -> list[tuple[int, int]]:
    """Random start/goal pairs at least a third of the city apart (non-trivial routes)."""
    rng = random.Random(seed)
    nodes = sorted(network.nodes)
    min_x, min_y, max_x, max_y = network.bounds()
    span = math.hypot(max_x - min_x, max_y - min_y)
    pairs: list[tuple[int, int]] = []
    while len(pairs) < count:
        s, t = rng.choice(nodes), rng.choice(nodes)
        if network.distance(s, t) >= span / 3:
            pairs.append((s, t))
    return pairs


# ------------------------------------------------------------------ E1 routing


def compare_routing(network: RoadNetwork, source: int, goal: int, repeat: int = 3) -> list[Row]:
    """Run BFS, Dijkstra and A* on one start/goal pair (used by the Lab table)."""
    rows = []
    for name, steps in routing.ALGORITHMS.items():

        def search(steps: Any = steps) -> routing.RouteResult:
            return routing.run_to_end(steps(network, source, goal, 0.0))

        m = measure(search, repeat)
        result = m.result
        rows.append(
            {
                "algorithm": name,
                "explored": result.explored,
                "cost_min": result.cost_s / 60 if result.found else math.nan,
                "hops": len(result.path) - 1 if result.found else 0,
                "time_ms": m.seconds * 1000,
                "peak_kb": m.peak_bytes / 1024,
            }
        )
    return rows


def routing_experiment(
    sizes: Sequence[int] = (10, 20, 32, 45, 71),
    pairs_per_size: int = 20,
    seed: int = 1,
    extra: Iterable[tuple[str, RoadNetwork]] = (),
    progress: Progress = _noop,
) -> list[Row]:
    """E1: work, time and memory of BFS / Dijkstra / A* as the city grows."""
    cities = [(f"grid {n}x{n}", generate_synthetic_city(seed, n)) for n in sizes]
    cities += list(extra)
    rows: list[Row] = []
    total = len(cities) * pairs_per_size
    done = 0
    for label, net in cities:
        for s, t in far_pairs(net, pairs_per_size, seed):
            for row in compare_routing(net, s, t, repeat=1):
                rows.append({"city": label, "junctions": len(net), **row})
            done += 1
            progress(done, total)
    return rows


def summarise_routing(rows: list[Row]) -> list[Row]:
    """Median of each measure per (city, algorithm)."""
    groups: dict[tuple[str, str], list[Row]] = {}
    for row in rows:
        groups.setdefault((row["city"], row["algorithm"]), []).append(row)
    out = []
    for (city, algorithm), items in groups.items():
        out.append(
            {
                "city": city,
                "junctions": items[0]["junctions"],
                "algorithm": algorithm,
                "explored": statistics.median(r["explored"] for r in items),
                "time_ms": statistics.median(r["time_ms"] for r in items),
                "peak_kb": statistics.median(r["peak_kb"] for r in items),
                "cost_min": statistics.median(r["cost_min"] for r in items),
            }
        )
    return out


# ------------------------------------------------------------------ E2 queues


def queue_experiment(
    sizes: Sequence[int] = (100, 1_000, 10_000, 50_000), seed: int = 3, progress: Progress = _noop
) -> list[Row]:
    """E2: push n items then pop them all - binary heap vs sorted list."""
    rows: list[Row] = []
    for k, n in enumerate(sizes):
        rng = random.Random(seed)
        values = [rng.random() for _ in range(n)]
        for name, cls in (("binary heap", BinaryHeap), ("sorted list", SortedListQueue)):

            def run(cls: Any = cls, values: list[float] = values) -> None:
                q = cls()
                for i, v in enumerate(values):
                    q.push(i, v)
                while len(q):
                    q.pop()

            m = measure(run, repeat=1)
            rows.append(
                {
                    "n": n,
                    "structure": name,
                    "time_ms": m.seconds * 1000,
                    "peak_kb": m.peak_bytes / 1024,
                }
            )
        progress(k + 1, len(sizes))
    return rows


# ------------------------------------------------------------------ E3 strategies


def strategy_experiment(
    scenarios: Sequence[str] = ("standard", "shortage", "simultaneous", "closures"),
    strategies: Sequence[str] | None = None,
    seeds: Sequence[int] = tuple(range(2026, 2036)),
    city: str = "synthetic",
    progress: Progress = _noop,
) -> list[Row]:
    """E3: run every strategy on identical incident streams and record the metrics."""
    keys = list(strategies or STRATEGIES)
    rows: list[Row] = []
    total = len(scenarios) * len(seeds)
    done = 0
    for scenario in scenarios:
        for seed in seeds:
            run = build_scenario(scenario, city, seed)
            for key in keys:
                engine = run.engine(make_strategy(key))
                engine.run_to_completion()
                rows.append({"scenario": scenario, "seed": seed, **summarize(engine).as_dict()})
            done += 1
            progress(done, total)
    return rows


def summarise_strategies(rows: list[Row]) -> list[Row]:
    """Median and spread of the main measures per (scenario, strategy), in minutes."""
    groups: dict[tuple[str, str], list[Row]] = {}
    for row in rows:
        groups.setdefault((row["scenario"], row["strategy"]), []).append(row)

    def med(items: list[Row], key: str) -> float:
        values = [r[key] for r in items if not math.isnan(r[key])]
        return statistics.median(values) / 60 if values else math.nan

    out = []
    for (scenario, strategy), items in groups.items():
        out.append(
            {
                "scenario": scenario,
                "strategy": strategy,
                "runs": len(items),
                "mean_response_min": med(items, "mean_response"),
                "p95_response_min": med(items, "p95_response"),
                "critical_mean_min": med(items, "critical_mean"),
                "critical_p95_min": med(items, "critical_p95"),
                "low_wait_min": med(items, "low_wait_mean"),
                "compute_ms": statistics.median(r["compute_ms"] for r in items),
                "explored": statistics.median(r["explored_nodes"] for r in items),
            }
        )
    return out


# ------------------------------------------------------------------ E4 Hungarian


def hungarian_experiment(
    sizes: Sequence[int] = (5, 10, 20, 40, 60, 80), seed: int = 4, progress: Progress = _noop
) -> list[Row]:
    """E4: runtime of our Hungarian implementation vs SciPy as n grows."""
    import numpy as np
    from scipy.optimize import linear_sum_assignment

    rows: list[Row] = []
    for k, n in enumerate(sizes):
        rng = random.Random(seed + n)
        cost = [[rng.uniform(0, 1000) for _ in range(n)] for _ in range(n)]
        array = np.array(cost)

        def ours_run(c: list[list[float]] = cost) -> list[tuple[int, int]]:
            return hungarian(c)

        def scipy_run(a: Any = array) -> Any:
            return linear_sum_assignment(a)

        ours = measure(ours_run, repeat=2, trace_memory=False)
        ref = measure(scipy_run, repeat=2, trace_memory=False)
        ours_total = sum(cost[i][j] for i, j in ours.result)
        r, c = ref.result
        rows.append(
            {
                "n": n,
                "ours_ms": ours.seconds * 1000,
                "scipy_ms": ref.seconds * 1000,
                "same_total": math.isclose(ours_total, float(array[r, c].sum()), rel_tol=1e-9),
            }
        )
        progress(k + 1, len(sizes))
    return rows


# ------------------------------------------------------------------ E6 aging


def aging_experiment(
    thresholds: Sequence[float | None] = (None, 300.0, 600.0, 1200.0, 2400.0),
    seeds: Sequence[int] = tuple(range(2026, 2034)),
    scenario: str = "shortage",
    progress: Progress = _noop,
) -> list[Row]:
    """E6: low-severity waiting time vs critical response for several aging periods."""
    rows: list[Row] = []
    total = len(thresholds) * len(seeds)
    done = 0
    for threshold in thresholds:
        for seed in seeds:
            strategy = HungarianDispatch()
            strategy.aging_threshold_s = threshold
            engine = build_scenario(scenario, seed=seed).engine(strategy)
            engine.run_to_completion()
            m = summarize(engine)
            rows.append(
                {
                    "aging_s": threshold if threshold is not None else 0,
                    "seed": seed,
                    "low_wait_min": m.low_wait_mean / 60,
                    "critical_mean_min": m.critical_mean / 60,
                    "max_wait_min": m.max_queue_wait / 60,
                }
            )
            done += 1
            progress(done, total)
    return rows


# ------------------------------------------------------------------ CSV


def write_csv(rows: list[Row], path: Path) -> Path:
    """Write rows to a CSV file (columns from the first row)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return path
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path
