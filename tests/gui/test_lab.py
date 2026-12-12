"""GUI-08 .. GUI-10: the Algorithm Lab (pytest-qt, off-screen)."""

import threading

import pytest

from nexus.algorithms import routing
from nexus.domain.city_sources import generate_synthetic_city
from nexus.ui.lab import AlgorithmLab


@pytest.fixture
def lab(qtbot):
    widget = AlgorithmLab()
    qtbot.addWidget(widget)
    widget.set_network(generate_synthetic_city(42, 12))
    yield widget
    widget.shutdown()


def test_lab_starts_with_a_pair_and_an_idle_search(lab):
    assert lab.source is not None and lab.goal is not None
    assert lab.steps == 0 and lab.result is None
    assert lab.step_button.isEnabled()


def test_gui08_next_step_settles_one_junction(lab):
    lab.step_button.click()
    assert lab.steps == 1
    assert lab.stat_labels["explored"].text() == "1"
    lab.step_button.click()
    assert lab.stat_labels["explored"].text() == "2"


def test_gui08_complete_matches_the_algorithm_run_directly(lab):
    for name in routing.ALGORITHMS:
        lab.algorithm_box.setCurrentIndex(lab.algorithm_box.findData(name))
        lab.complete_button.click()
        expected = routing.ALGORITHMS[name](lab.network, lab.source, lab.goal, 0.0)
        direct = routing.run_to_end(expected)
        assert lab.result.path == direct.path
        assert lab.steps == direct.explored
        assert not lab.step_button.isEnabled()


def test_gui09_blocked_road_is_avoided(lab):
    lab.algorithm_box.setCurrentIndex(lab.algorithm_box.findData("Dijkstra"))
    lab.complete_button.click()
    first = lab.result
    u, v = first.path[len(first.path) // 2], first.path[len(first.path) // 2 + 1]
    lab.toggle_block(u, v)
    assert lab.result is None  # blocking resets the search
    lab.complete_button.click()
    path = lab.result.path
    assert (u, v) not in set(zip(path, path[1:], strict=False))
    assert lab.result.cost_s >= first.cost_s
    assert lab.stat_labels["cost"].text().endswith("min")


def test_gui09_sandbox_does_not_touch_the_live_city(qtbot):
    city = generate_synthetic_city(42, 12)
    widget = AlgorithmLab()
    qtbot.addWidget(widget)
    widget.set_network(city)
    road = next(iter(city.roads()))
    widget.toggle_block(road.u, road.v)
    assert widget.network.closed_roads and not city.closed_roads
    widget.clear_blocks()
    assert not widget.network.closed_roads


def test_pick_start_then_goal(lab):
    nodes = sorted(lab.network.nodes)
    lab.pick_node(nodes[0])
    assert lab.source == nodes[0] and lab.goal is None
    assert not lab.step_button.isEnabled()
    lab.pick_node(nodes[-1])
    assert lab.goal == nodes[-1] and lab.step_button.isEnabled()


def test_compare_fills_three_rows(lab):
    lab.compare_button.click()
    assert lab.compare_table.rowCount() == 3
    costs = {lab.compare_table.item(r, 2).text() for r in range(1, 3)}
    assert len(costs) == 1  # Dijkstra and A* agree on the optimal time


def test_gui10_benchmark_runs_on_a_worker_thread(lab, qtbot):
    seen = {}

    def job(progress):
        seen["thread"] = threading.current_thread()
        progress(1, 2)
        progress(2, 2)
        return [{"n": 10, "ours_ms": 1.0, "scipy_ms": 0.1, "same_total": True}]

    lab.start_job("e4", job)
    assert lab.benchmark_running() or lab.last_rows
    qtbot.waitUntil(lambda: bool(lab.last_rows), timeout=5000)
    assert seen["thread"] is not threading.main_thread()
    assert lab.bench_table.rowCount() == 1
    assert lab.run_button.isEnabled()


def test_gui10_benchmark_can_be_cancelled(lab, qtbot):
    release = threading.Event()
    messages = []
    lab.message.connect(lambda level, text: messages.append(text))

    def job(progress):
        release.wait(5)
        progress(1, 1)  # raises once cancelled
        return []

    lab.start_job("e2", job)
    lab.cancel_button.click()
    release.set()
    qtbot.waitUntil(lambda: lab.run_button.isEnabled(), timeout=5000)
    assert messages == ["Benchmark cancelled."]


def test_real_benchmark_charts(lab, qtbot):
    lab.experiment_box.setCurrentIndex(lab.experiment_box.findData("e4"))
    lab.run_button.click()
    qtbot.waitUntil(lambda: bool(lab.last_rows), timeout=30000)
    assert all(row["same_total"] for row in lab.last_rows)


def test_d009_e2_cancel_responds_within_seconds():
    """D-009: Cancel is checked between sizes, so no single E2 size may run for long.

    Cancel just before the largest size and time how long the job takes to stop.
    """
    import time

    from nexus.analytics import benchmark
    from nexus.ui.lab import E2_SIZES, CancelledError

    asked: dict[str, float] = {}

    def progress(done, total):
        if "at" in asked:
            raise CancelledError
        if done == total - 1:
            asked["at"] = time.perf_counter()

    def job():
        try:
            benchmark.queue_experiment(sizes=E2_SIZES, progress=progress)
        except CancelledError:
            asked["stopped"] = time.perf_counter()

    worker = threading.Thread(target=job, daemon=True)
    worker.start()
    worker.join(timeout=45)
    assert "stopped" in asked, "the largest E2 size ran for over 45 s"
    assert asked["stopped"] - asked["at"] < 20.0  # ~3 s normally; slack for slow PCs
