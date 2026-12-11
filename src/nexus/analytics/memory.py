"""Time and memory measurement of a single call.

Time and memory are measured in *separate* runs: ``tracemalloc`` records every
allocation, which slows code down several times, so timing a traced run would
be misleading. Time is the best of ``repeat`` runs (least disturbed by other
programs); memory is the peak traced while one run executes.
"""

from __future__ import annotations

import time
import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Measurement(Generic[T]):
    """Result of a call plus how long it took and the peak memory it allocated."""

    result: T
    seconds: float
    peak_bytes: int


def measure(fn: Callable[[], T], repeat: int = 3, trace_memory: bool = True) -> Measurement[T]:
    """Call ``fn`` and return its result, best wall time and peak allocated memory."""
    best = float("inf")
    result = fn()
    for _ in range(max(1, repeat)):
        started = time.perf_counter()
        result = fn()
        best = min(best, time.perf_counter() - started)
    peak = 0
    if trace_memory:
        was_tracing = tracemalloc.is_tracing()
        if not was_tracing:
            tracemalloc.start()
        tracemalloc.reset_peak()
        baseline, _ = tracemalloc.get_traced_memory()
        fn()
        _, peak_now = tracemalloc.get_traced_memory()
        peak = max(0, peak_now - baseline)
        if not was_tracing:
            tracemalloc.stop()
    return Measurement(result, best, peak)
