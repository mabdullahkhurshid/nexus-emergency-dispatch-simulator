"""Run the controlled experiments E1-E7 and write CSVs to benchmarks/results/.

Usage:  python benchmarks/run_experiments.py [e1 e2 ...]     (default: all)

E5 (profiling before/after) has its own script, profile_dispatch.py, because it
must be run once before and once after the optimisation.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from nexus.analytics import benchmark
from nexus.analytics.metrics import summarize
from nexus.dispatch.strategies import PrepositionDispatch
from nexus.simulation.scenarios import build_scenario, load_city

OUT = Path(__file__).parent / "results"
SEEDS = tuple(range(2026, 2036))  # 10 seeds


def progress(done: int, total: int) -> None:
    print(f"\r  {done}/{total}", end="", flush=True)


def e1() -> None:
    lahore = load_city("lahore", 0)
    rows = benchmark.routing_experiment(
        sizes=(10, 20, 32, 45, 71), pairs_per_size=20, extra=[("Lahore (OSM)", lahore)],
        progress=progress,
    )
    benchmark.write_csv(rows, OUT / "e1_routing_raw.csv")
    benchmark.write_csv(benchmark.summarise_routing(rows), OUT / "e1_routing.csv")


def e2() -> None:
    sizes = (100, 1_000, 10_000, 50_000, 100_000)
    rows = benchmark.queue_experiment(sizes=sizes, progress=progress)
    benchmark.write_csv(rows, OUT / "e2_queues.csv")


def e3() -> None:
    rows = benchmark.strategy_experiment(
        scenarios=("standard", "simultaneous", "closures", "shortage"), seeds=SEEDS,
        progress=progress,
    )
    benchmark.write_csv(rows, OUT / "e3_strategies_raw.csv")
    benchmark.write_csv(benchmark.summarise_strategies(rows), OUT / "e3_strategies.csv")
    lahore = benchmark.strategy_experiment(
        scenarios=("standard", "shortage"), seeds=SEEDS[:3], city="lahore", progress=progress
    )
    benchmark.write_csv(lahore, OUT / "e3_lahore_raw.csv")
    benchmark.write_csv(benchmark.summarise_strategies(lahore), OUT / "e3_lahore.csv")


def e4() -> None:
    rows = benchmark.hungarian_experiment(sizes=(5, 10, 20, 40, 80, 120, 160), progress=progress)
    benchmark.write_csv(rows, OUT / "e4_hungarian.csv")


def e6() -> None:
    rows = benchmark.aging_experiment(seeds=SEEDS, progress=progress)
    benchmark.write_csv(rows, OUT / "e6_aging_raw.csv")
    summary = []
    for threshold in sorted({r["aging_s"] for r in rows}):
        group = [r for r in rows if r["aging_s"] == threshold]
        summary.append({
            "aging_min": threshold / 60,
            "low_wait_min": sum(r["low_wait_min"] for r in group) / len(group),
            "critical_mean_min": sum(r["critical_mean_min"] for r in group) / len(group),
            "max_wait_min": sum(r["max_wait_min"] for r in group) / len(group),
            "runs": len(group),
        })
    benchmark.write_csv(summary, OUT / "e6_aging.csv")


def e7() -> None:
    """Pre-positioning: V6 re-planning interval (None = V5 behaviour)."""
    rows = []
    intervals = (None, 900.0, 1800.0, 3600.0)
    total, done = len(intervals) * 2 * len(SEEDS[:5]), 0
    for city in ("synthetic", "lahore"):
        for seed in SEEDS[:5]:
            run = build_scenario("standard", city, seed)
            for interval in intervals:
                strategy = PrepositionDispatch()
                strategy.reposition_interval_s = interval
                engine = run.engine(strategy)
                engine.run_to_completion()
                m = summarize(engine)
                rows.append({
                    "city": city,
                    "seed": seed,
                    "interval_min": 0 if interval is None else interval / 60,
                    "mean_response_min": m.mean_response / 60,
                    "critical_mean_min": m.critical_mean / 60,
                    "p95_response_min": m.p95_response / 60,
                })
                done += 1
                progress(done, total)
    benchmark.write_csv(rows, OUT / "e7_preposition.csv")


EXPERIMENTS = {"e1": e1, "e2": e2, "e3": e3, "e4": e4, "e6": e6, "e7": e7}


def main(names: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "environment.json").write_text(json.dumps(benchmark.environment(), indent=2))
    for name in names or list(EXPERIMENTS):
        start = time.perf_counter()
        print(f"{name} ...", flush=True)
        EXPERIMENTS[name]()
        print(f"\r  done in {time.perf_counter() - start:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
