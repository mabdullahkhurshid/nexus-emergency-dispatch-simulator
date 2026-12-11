"""GUI-11 (replay), run history, export, heat map and strategy comparison."""

import pytest
from PySide6.QtWidgets import QMessageBox

from nexus.persistence.repository import Repository
from nexus.simulation.frames import live_frame
from nexus.ui.main_window import MainWindow


@pytest.fixture
def window(qtbot, tmp_path, monkeypatch):
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: messages.append(a[2]))
    win = MainWindow(repository=Repository(tmp_path / "runs.db"))
    qtbot.addWidget(win)
    win.messages = messages
    yield win
    win.close()


def test_tabs_present(window):
    names = [window.tabs.tabText(i) for i in range(window.tabs.count())]
    assert names == ["Command Centre", "Algorithm Lab", "Replay", "Analytics"]


def test_gui11_replay_slider_matches_the_live_state(window):
    window.controller.advance(1800)
    engine = window.controller.engine
    replay = window.replay
    replay.source_box.setCurrentIndex(0)
    replay.load_selected()
    assert replay.slider.maximum() == int(engine.now)
    replay.slider.setValue(replay.slider.maximum())
    live = {u.id: u.status for u in live_frame(engine).units}
    shown = {uid: item.status for uid, item in replay.map._units.items()}
    assert shown == live
    replay.slider.setValue(0)
    assert all(item.status == "available" for item in replay.map._units.values())
    assert replay.decision_list.count() == 0


def test_save_run_lists_it_and_replays_it(window):
    window.controller.advance(1200)
    run_id = window.analytics.save_current()
    assert run_id is not None
    assert window.analytics.runs_table.rowCount() == 1
    assert window.analytics.type_table.rowCount() >= 1  # SQL breakdown of the selected run
    replay = window.replay
    assert replay.source_box.count() == 2  # current run + the saved one
    replay.source_box.setCurrentIndex(1)
    replay.load_selected()
    assert replay.title.text().startswith(f"Saved run #{run_id}")
    replay.slider.setValue(600)
    assert len(replay.map._units) == len(window.controller.engine.units)
    window.analytics.runs_table.selectRow(0)
    window.analytics.delete_selected()
    assert window.analytics.runs_table.rowCount() == 0


def test_export_html_and_csv(window, tmp_path):
    window.controller.advance(900)
    html = window.analytics.export("html", tmp_path / "report.html")
    csv_path = window.analytics.export("csv", tmp_path / "incidents.csv")
    assert html.exists() and csv_path.exists()


def test_export_error_is_friendly(window, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert window.analytics.export("csv", blocker / "x.csv") is None
    assert window.messages and "Choose a folder" in window.messages[-1]


def test_heat_map_toggle(window):
    window.controller.advance(3600)
    window.centre.heat_button.setChecked(True)
    assert window.centre.map._heat_item is not None
    window.centre.heat_button.setChecked(False)
    assert window.centre.map._heat_item is None


def test_strategy_comparison_runs_in_background(window, qtbot):
    tab = window.analytics
    tab.compare_scenario.setCurrentIndex(tab.compare_scenario.findData("single"))
    tab.seeds_box.setValue(1)
    tab.compare_button.click()
    assert not tab.compare_button.isEnabled()
    qtbot.waitUntil(lambda: bool(tab.last_comparison), timeout=60000)
    assert [r["strategy"] for r in tab.last_comparison] == ["v1", "v2", "v3", "v4", "v5", "v6"]
    assert tab.compare_table.rowCount() == 6
    qtbot.waitUntil(tab.compare_button.isEnabled, timeout=5000)
