"""DB-01 .. DB-05 (SQLite run history), REP-01 .. REP-03 (report export)."""

import csv
import sqlite3

import pytest

from nexus.analytics.report import CSV_COLUMNS, export_csv, export_html, html_report
from nexus.dispatch.strategies import make_strategy
from nexus.domain.models import IncidentType, Severity
from nexus.errors import PersistenceError
from nexus.persistence.repository import Repository, default_db_path
from nexus.simulation.frames import replay_frame
from nexus.simulation.scenarios import build_scenario


@pytest.fixture(scope="module")
def finished():
    engine = build_scenario("standard", seed=2026).engine(make_strategy("v5"))
    engine.run_until(5400)
    return engine


@pytest.fixture
def repo(tmp_path):
    return Repository(tmp_path / "nexus.db")


def test_db01_fresh_database_has_schema(repo):
    with sqlite3.connect(repo.path) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    assert {"runs", "units", "incidents", "decisions", "trips"} <= tables
    assert version == 1
    assert repo.list_runs() == []


def test_db02_save_and_load_round_trip(repo, finished):
    run_id = repo.save_run(finished, city="synthetic", scenario="standard", seed=2026)
    run = repo.load_run(run_id)
    assert run.strategy == "v5" and run.seed == 2026
    assert len(run.incidents) == len(finished.incidents)
    assert sum(len(t) for t in run.trips_by_unit.values()) == len(finished.trips)
    assert len(run.decisions) == len(finished.decisions)
    assert set(run.unit_types) == set(finished.units)
    original = {i.id: i for i in finished.incidents.values()}
    for inc in run.incidents:
        assert inc.reported_s == original[inc.id].reported_at
        assert inc.resolved_s == original[inc.id].resolved_at
    summary = repo.list_runs()[0]
    assert summary.id == run_id and summary.incidents == len(finished.incidents)


def test_db02_saved_run_replays(repo, finished):
    run = repo.load_run(repo.save_run(finished, city="synthetic", scenario="standard", seed=2026))
    frame = replay_frame(
        finished.network, 1800, run.unit_types, run.home_nodes, run.trips_by_unit, run.incidents
    )
    assert len(frame.units) == len(finished.units)


def test_db03_sql_average_matches_python(repo, finished):
    run_id = repo.save_run(finished, city="synthetic", scenario="standard", seed=2026)
    by_type = {t: (n, mean) for t, n, mean in repo.response_by_type(run_id)}
    for kind in IncidentType:
        times = [
            i.response_time_s
            for i in finished.incidents.values()
            if i.type is kind and i.response_time_s is not None
        ]
        if times:
            assert by_type[kind.value][1] == pytest.approx(sum(times) / len(times))


def test_db04_injection_text_is_stored_literally(repo):
    engine = build_scenario("single", seed=1).engine(make_strategy("v5"))
    engine.run_until(60)
    evil = "x'); DROP TABLE runs; --"
    incident = engine.add_incident(
        next(iter(engine.network.nodes)), IncidentType.CRIME, Severity.LOW, note=evil
    )
    run_id = repo.save_run(engine, city="synthetic", scenario="single", seed=1)
    with sqlite3.connect(repo.path) as conn:
        note = conn.execute(
            "SELECT note FROM incidents WHERE run_id = ? AND id = ?", (run_id, incident.id)
        ).fetchone()[0]
    assert note == evil
    assert len(repo.list_runs()) == 1  # the runs table still exists


def test_db05_failed_save_rolls_back(repo, finished, monkeypatch):
    def boom(*_args):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(Repository, "_insert_trips", boom)
    with pytest.raises(PersistenceError) as info:
        repo.save_run(finished, city="synthetic", scenario="standard", seed=2026)
    assert "could not be saved" in info.value.user_message
    with sqlite3.connect(repo.path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0] == 0


def test_delete_cascades(repo, finished):
    run_id = repo.save_run(finished, city="synthetic", scenario="standard", seed=2026)
    repo.delete_run(run_id)
    with sqlite3.connect(repo.path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM trips").fetchone()[0] == 0
    with pytest.raises(PersistenceError):
        repo.load_run(run_id)


def test_strategy_table(repo, finished):
    repo.save_run(finished, city="synthetic", scenario="standard", seed=2026)
    rows = repo.strategy_table()
    assert rows[0][:3] == ("standard", "v5", 1)


def test_unopenable_database(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    with pytest.raises(PersistenceError):
        Repository(blocker / "nexus.db")


def test_default_db_path_respects_override(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXUS_DATA_DIR", str(tmp_path))
    assert default_db_path() == tmp_path / "nexus.db"


def test_rep01_html_report(finished, tmp_path):
    text = html_report(finished, city="Synthetic", scenario="Standard day")
    assert "After-action report" in text and finished.strategy.name in text
    assert "Mean response" in text and "INC-001" in text
    path = export_html(finished, tmp_path / "r" / "report.html", city="S", scenario="T")
    assert path.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_rep01_notes_are_escaped():
    engine = build_scenario("single", seed=1).engine(make_strategy("v5"))
    engine.add_incident(
        next(iter(engine.network.nodes)),
        IncidentType.CRIME,
        Severity.LOW,
        note="<script>alert(1)</script>",
    )
    engine.run_until(30)
    engine.decisions.clear()
    assert "<script>" not in html_report(engine, city="<b>", scenario="s")


def test_rep02_csv(finished, tmp_path):
    path = export_csv(finished, tmp_path / "incidents.csv")
    with path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert list(rows[0]) == CSV_COLUMNS
    assert len(rows) == len(finished.incidents)


def test_rep03_unwritable_destination(finished, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    for export in (export_csv,):
        with pytest.raises(PersistenceError) as info:
            export(finished, blocker / "out.csv")
        assert "Choose a folder" in info.value.user_message
    with pytest.raises(PersistenceError):
        export_html(finished, blocker / "out.html", city="c", scenario="s")
