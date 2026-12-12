"""GUI-01 .. GUI-07, GUI-12, CMD-01 .. CMD-05 and ERR-02 (pytest-qt, off-screen)."""

import logging

import pytest
from PySide6.QtWidgets import QDialog, QMessageBox

from nexus import __main__ as app_main
from nexus.analytics.metrics import live_kpis
from nexus.domain.models import IncidentType, RequestStatus, Severity
from nexus.errors import ValidationError
from nexus.ui.controller import SimulationController
from nexus.ui.main_window import IncidentDialog, MainWindow


@pytest.fixture
def window(qtbot, monkeypatch):
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: messages.append(a[2]))
    win = MainWindow()
    qtbot.addWidget(win)
    win.messages = messages
    return win


def _a_road(engine):
    road = next(r for r in engine.network.roads() if engine.network.is_open(r.u, r.v))
    return road.u, road.v


def test_gui01_launch(window):
    assert window.windowTitle().startswith("NEXUS")
    assert window.tabs.tabText(0) == "Command Centre"
    assert window.centre.map.network is window.controller.engine.network


def test_gui02_start_pause(window, qtbot):
    window.play_button.click()
    assert window.controller.running and "ACTIVE" in window.status_pill.text()
    before = window.controller.engine.now
    qtbot.wait(200)
    assert window.controller.engine.now > before
    window.play_button.click()
    assert not window.controller.running and "PAUSED" in window.status_pill.text()


def test_gui03_kpi_bar_matches_engine(window):
    window.controller.advance(1800)
    window._refresh_panels()
    k = live_kpis(window.controller.engine)
    assert window.kpis.cards["resolved"].value.text() == f"{int(k['resolved']):02d}"
    assert window.kpis.cards["available"].value.text().startswith(f"{int(k['available']):02d}/")


def test_gui04_clicking_a_road_closes_it(window):
    engine = window.controller.engine
    u, v = _a_road(engine)
    window.centre.map.roadClicked.emit(u, v)
    assert not engine.network.is_open(u, v)
    assert window.centre.map._closed_item is not None


def test_gui05_manual_incident_appears_in_queue(window):
    window.controller.add_incident(5, IncidentType.MEDICAL, Severity.CRITICAL)
    window._refresh_panels()
    ids = window.centre.queue._ids
    assert any(i.startswith("INC-M") for i in ids)


def test_gui05_report_incident_through_dialog(window, monkeypatch):
    """Clicking the map and pressing OK in the dialog adds the chosen incident."""

    def accept_fire_critical(dialog):
        dialog.kind.setCurrentIndex(dialog.kind.findData(IncidentType.FIRE))
        dialog.severity.setCurrentIndex(dialog.severity.findData(Severity.CRITICAL))
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(IncidentDialog, "exec", accept_fire_critical)
    engine = window.controller.engine
    before = set(engine.incidents)
    window.centre.map.nodeClicked.emit(5)
    added = [engine.incidents[i] for i in engine.incidents if i not in before]
    assert len(added) == 1
    assert added[0].type is IncidentType.FIRE
    assert added[0].severity is Severity.CRITICAL
    assert added[0].node == 5


def test_gui06_selecting_incident_shows_explanation(window):
    window.controller.advance(1500)
    incident = window.controller.engine.active_incidents()[0]
    window._select_incident(incident.id)
    assert f"Dispatch decision - {incident.id}" in window.centre.explanation.toPlainText()


def test_cmd01_cmd02_undo_redo_road(window):
    c = window.controller
    u, v = _a_road(c.engine)
    c.toggle_road(u, v)
    assert not c.engine.network.is_open(u, v)
    c.undo()
    assert c.engine.network.is_open(u, v)
    c.redo()
    assert not c.engine.network.is_open(u, v)


def test_cmd03_undo_incident_before_dispatch(window):
    c = window.controller
    for unit in c.engine.units.values():  # make sure nothing can be dispatched
        unit.status = unit.status.ON_SCENE
    c.add_incident(5, IncidentType.MEDICAL, Severity.LOW)
    added = [i for i in c.engine.incidents if i.startswith("INC-M")]
    assert added
    c.undo()
    assert not any(i.startswith("INC-M") for i in c.engine.incidents)


def test_cmd04_undo_refused_after_dispatch(window):
    c = window.controller
    c.add_incident(5, IncidentType.MEDICAL, Severity.CRITICAL)
    inc_id = next(i for i in c.engine.incidents if i.startswith("INC-M"))
    assert c.engine.incidents[inc_id].requests[0].status is RequestStatus.ASSIGNED
    c.undo()
    assert inc_id in c.engine.incidents  # state unchanged
    assert window.messages and "cannot be undone" in window.messages[-1]


def test_cmd05_new_action_clears_redo(window):
    c = window.controller
    u, v = _a_road(c.engine)
    c.toggle_road(u, v)
    c.undo()
    assert c.undo_stack.canRedo()
    c.add_incident(5, IncidentType.CRIME, Severity.LOW)
    assert not c.undo_stack.canRedo()


def test_gui07_undo_redo_buttons_enable(window):
    c = window.controller
    assert not window.undo_button.isEnabled()
    c.toggle_road(*_a_road(c.engine))
    assert window.undo_button.isEnabled() and not window.redo_button.isEnabled()
    c.undo()
    assert window.redo_button.isEnabled()


def test_gui12_close_while_running_stops_timer(window):
    window.controller.play()
    window.close()
    assert not window.controller.running


def test_val01_speed_validated(qtbot):
    c = SimulationController()
    with pytest.raises(ValidationError):
        c.set_speed(3)
    c.set_speed(64)
    assert c.speed == 64


def test_err02_global_handler_logs_and_shows_message(tmp_path, monkeypatch, qtbot):
    from nexus.logging_setup import configure_logging

    log_file = configure_logging(tmp_path)
    shown = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: shown.append(a[2]))
    try:
        raise ZeroDivisionError("boom")
    except ZeroDivisionError as exc:
        app_main.handle_exception(type(exc), exc, exc.__traceback__)
    for h in logging.getLogger("nexus").handlers:
        h.flush()
    assert "ZeroDivisionError" in log_file.read_text(encoding="utf-8")
    assert shown and "still running" in shown[0]


def test_undo_button_says_what_it_undoes_and_why_not(window):
    """Undo names the action it will reverse, and is off (with the reason) when it can't."""
    c = window.controller
    u, v = _a_road(c.engine)
    c.toggle_road(u, v)
    assert window.undo_button.isEnabled()
    assert f"Close road {u}-{v}" in window.undo_button.toolTip()
    c.undo()
    assert f"Close road {u}-{v}" in window.redo_button.toolTip()
    c.add_incident(5, IncidentType.MEDICAL, Severity.CRITICAL)  # a unit is sent at once
    assert not window.undo_button.isEnabled()
    assert "cannot be undone" in window.undo_button.toolTip()


def test_undo_button_turns_off_once_a_unit_is_sent(window):
    c = window.controller
    for unit in c.engine.units.values():  # nobody free: the incident waits
        unit.status = unit.status.ON_SCENE
    c.add_incident(5, IncidentType.MEDICAL, Severity.LOW)
    assert window.undo_button.isEnabled()
    assert "INC-M" in window.undo_button.toolTip()
    inc = next(i for i in c.engine.incidents.values() if i.id.startswith("INC-M"))
    inc.requests[0].status = RequestStatus.ASSIGNED  # as if a unit has just been sent
    c.frameReady.emit()
    assert not window.undo_button.isEnabled()
    assert "cannot be undone" in window.undo_button.toolTip()
