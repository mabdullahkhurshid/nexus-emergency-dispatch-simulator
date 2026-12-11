"""E5: dispatch compute time on the heaviest cases (run before and after optimising).

Usage: python benchmarks/profile_dispatch.py <label>
Appends one row per (case, strategy) to benchmarks/results/e5_profile.csv.
"""

import csv
import sys
import time
from pathlib import Path

from nexus.analytics.metrics import summarize
from nexus.dispatch.strategies import make_strategy
from nexus.simulation.scenarios import build_scenario

CASES = [("lahore", "shortage"), ("lahore", "standard"), ("synthetic", "shortage")]
STRATEGIES = ["v3", "v4", "v5", "v6"]
OUT = Path(__file__).parent / "results" / "e5_profile.csv"


def main(label: str) -> None:
    new = not OUT.exists()
    with OUT.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        if new:
            writer.writerow(["label", "city", "scenario", "strategy", "wall_s", "compute_s",
                             "searches", "explored", "mean_response_min"])
        for city, scenario in CASES:
            run = build_scenario(scenario, city, 2026)
            for key in STRATEGIES:
                engine = run.engine(make_strategy(key))
                start = time.perf_counter()
                engine.run_to_completion()
                wall = time.perf_counter() - start
                m = summarize(engine)
                row = [label, city, scenario, key, round(wall, 2),
                       round(engine.stats.compute_s, 2), engine.stats.searches,
                       engine.stats.explored_nodes, round(m.mean_response / 60, 3)]
                writer.writerow(row)
                handle.flush()
                print(*row, flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "run")
