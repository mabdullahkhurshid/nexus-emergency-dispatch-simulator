"""Run history in SQLite (standard library ``sqlite3``).

Every finished (or stopped) run can be saved: its settings, metrics, incidents,
dispatch decisions and unit journeys. Saved runs can be replayed and compared
with SQL. Rules followed throughout:

* **Parameterised queries only** (``?`` placeholders): user text such as an
  incident note is never pasted into SQL, so it cannot change the query (DB-04).
* **One transaction per save** (``with connection:``): a run is stored
  completely or not at all (DB-05).
* **Foreign keys** with ``ON DELETE CASCADE``, so deleting a run removes its rows.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from nexus.analytics.metrics import summarize
from nexus.errors import PersistenceError
from nexus.simulation.engine import SimulationEngine, Trip
from nexus.simulation.frames import ReplayIncident

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT    NOT NULL,
    city         TEXT    NOT NULL,
    scenario     TEXT    NOT NULL,
    strategy     TEXT    NOT NULL,
    seed         INTEGER NOT NULL,
    sim_time_s   REAL    NOT NULL,
    metrics_json TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS units (
    run_id    INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    id        TEXT    NOT NULL,
    type      TEXT    NOT NULL,
    home_node INTEGER NOT NULL,
    PRIMARY KEY (run_id, id)
);
CREATE TABLE IF NOT EXISTS incidents (
    run_id       INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    id           TEXT    NOT NULL,
    type         TEXT    NOT NULL,
    severity     INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 4),
    node         INTEGER NOT NULL,
    sector       INTEGER NOT NULL,
    reported_s   REAL    NOT NULL,
    arrival_s    REAL,
    resolved_s   REAL,
    note         TEXT    NOT NULL DEFAULT '',
    PRIMARY KEY (run_id, id)
);
CREATE TABLE IF NOT EXISTS decisions (
    run_id      INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    seq         INTEGER NOT NULL,
    time_s      REAL    NOT NULL,
    incident_id TEXT    NOT NULL,
    unit_id     TEXT,
    eta_s       REAL,
    reason      TEXT    NOT NULL,
    PRIMARY KEY (run_id, seq)
);
CREATE TABLE IF NOT EXISTS trips (
    run_id     INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    seq        INTEGER NOT NULL,
    unit_id    TEXT    NOT NULL,
    start_s    REAL    NOT NULL,
    path_json  TEXT    NOT NULL,
    times_json TEXT    NOT NULL,
    purpose    TEXT    NOT NULL,
    request_id TEXT,
    PRIMARY KEY (run_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_incidents_type ON incidents(run_id, type);
"""


def default_db_path() -> Path:
    """Where the run history lives (``NEXUS_DATA_DIR`` overrides it, e.g. in tests)."""
    base = os.environ.get("NEXUS_DATA_DIR")
    if base:
        return Path(base) / "nexus.db"
    root = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(root) / "NEXUS" / "nexus.db"


@dataclass(frozen=True)
class RunSummary:
    """One row of the run-history list."""

    id: int
    created_at: str
    city: str
    scenario: str
    strategy: str
    seed: int
    incidents: int
    mean_response_s: float | None


@dataclass
class SavedRun:
    """A run read back from the database, ready to replay."""

    id: int
    city: str
    scenario: str
    strategy: str
    seed: int
    sim_time_s: float
    metrics: dict[str, Any]
    unit_types: dict[str, str] = field(default_factory=dict)
    home_nodes: dict[str, int] = field(default_factory=dict)
    incidents: list[ReplayIncident] = field(default_factory=list)
    trips_by_unit: dict[str, list[Trip]] = field(default_factory=dict)
    decisions: list[tuple[float, str, str | None, str]] = field(default_factory=list)


class Repository:
    """Saves runs to, and reads them from, one SQLite file."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as conn:
                conn.executescript(SCHEMA)
                conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        except (OSError, sqlite3.Error) as exc:
            raise PersistenceError(
                f"Cannot open database {self.path}: {exc}",
                user_message="The run history could not be opened. Runs will not be saved.",
            ) from exc

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    # -------------------------------------------------------------- writing
    def save_run(self, engine: SimulationEngine, *, city: str, scenario: str, seed: int) -> int:
        """Store a run in one transaction and return its id."""
        metrics = summarize(engine).as_dict()
        try:
            with self._connect() as conn, conn:  # second ``conn``: commit or roll back
                cur = conn.execute(
                    "INSERT INTO runs (created_at, city, scenario, strategy, seed, sim_time_s,"
                    " metrics_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        datetime.now(UTC).isoformat(timespec="seconds"),
                        city,
                        scenario,
                        engine.strategy.key,
                        seed,
                        engine.now,
                        json.dumps(metrics, allow_nan=True),
                    ),
                )
                run_id = int(cur.lastrowid or 0)
                self._insert_details(conn, run_id, engine)
        except sqlite3.Error as exc:
            raise PersistenceError(
                f"Saving run failed: {exc}", user_message="The run could not be saved."
            ) from exc
        return run_id

    def _insert_details(
        self, conn: sqlite3.Connection, run_id: int, engine: SimulationEngine
    ) -> None:
        net = engine.network
        conn.executemany(
            "INSERT INTO units VALUES (?, ?, ?, ?)",
            [(run_id, u.id, u.type.value, u.home_node) for u in engine.units.values()],
        )
        conn.executemany(
            "INSERT INTO incidents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    run_id,
                    i.id,
                    i.type.value,
                    int(i.severity),
                    i.node,
                    net.sector_of(i.node),
                    i.reported_at,
                    i.first_arrival,
                    i.resolved_at,
                    i.note,
                )
                for i in engine.incidents.values()
            ],
        )
        conn.executemany(
            "INSERT INTO decisions VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (run_id, k, d.time_s, d.incident_id, d.unit_id, d.eta_s, d.reason)
                for k, d in enumerate(engine.decisions)
            ],
        )
        self._insert_trips(conn, run_id, engine.trips)

    def _insert_trips(self, conn: sqlite3.Connection, run_id: int, trips: list[Trip]) -> None:
        conn.executemany(
            "INSERT INTO trips VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    run_id,
                    k,
                    t.unit_id,
                    t.start_s,
                    json.dumps(t.path),
                    json.dumps([round(x, 2) for x in t.times]),
                    t.purpose,
                    t.request_id,
                )
                for k, t in enumerate(trips)
            ],
        )

    def delete_run(self, run_id: int) -> None:
        """Delete a run and (by cascade) everything recorded for it."""
        with self._connect() as conn, conn:
            conn.execute("DELETE FROM runs WHERE id = ?", (run_id,))

    # -------------------------------------------------------------- reading
    def list_runs(self) -> list[RunSummary]:
        """All saved runs, newest first, with their incident count and mean response."""
        query = """
            SELECT r.id, r.created_at, r.city, r.scenario, r.strategy, r.seed,
                   COUNT(i.id) AS incidents,
                   AVG(i.arrival_s - i.reported_s) AS mean_response
            FROM runs r LEFT JOIN incidents i ON i.run_id = r.id
            GROUP BY r.id ORDER BY r.id DESC
        """
        with self._connect() as conn:
            return [RunSummary(*tuple(row)) for row in conn.execute(query)]

    def load_run(self, run_id: int) -> SavedRun:
        """Read a whole run back, for replay."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            if row is None:
                raise PersistenceError(
                    f"No run {run_id}", user_message=f"Saved run {run_id} was not found."
                )
            run = SavedRun(
                id=row["id"],
                city=row["city"],
                scenario=row["scenario"],
                strategy=row["strategy"],
                seed=row["seed"],
                sim_time_s=row["sim_time_s"],
                metrics=json.loads(row["metrics_json"]),
            )
            for u in conn.execute("SELECT * FROM units WHERE run_id = ? ORDER BY id", (run_id,)):
                run.unit_types[u["id"]] = u["type"]
                run.home_nodes[u["id"]] = u["home_node"]
            for i in conn.execute(
                "SELECT * FROM incidents WHERE run_id = ? ORDER BY reported_s", (run_id,)
            ):
                title = {"traffic": "Traffic accident", "medical": "Medical emergency"}.get(
                    i["type"], str(i["type"]).capitalize()
                )
                run.incidents.append(
                    ReplayIncident(
                        i["id"], i["severity"], title, i["node"], i["reported_s"], i["resolved_s"]
                    )
                )
            for t in conn.execute("SELECT * FROM trips WHERE run_id = ? ORDER BY seq", (run_id,)):
                trip = Trip(
                    t["unit_id"],
                    t["start_s"],
                    tuple(json.loads(t["path_json"])),
                    tuple(json.loads(t["times_json"])),
                    t["purpose"],
                    t["request_id"],
                )
                run.trips_by_unit.setdefault(trip.unit_id, []).append(trip)
            run.decisions = [
                (d["time_s"], d["incident_id"], d["unit_id"], d["reason"])
                for d in conn.execute(
                    "SELECT * FROM decisions WHERE run_id = ? ORDER BY seq", (run_id,)
                )
            ]
        return run

    def response_by_type(self, run_id: int) -> list[tuple[str, int, float | None]]:
        """Average response time per incident type, worked out in SQL (DB-03)."""
        query = """
            SELECT type, COUNT(*) AS n, AVG(arrival_s - reported_s) AS mean_response
            FROM incidents WHERE run_id = ? GROUP BY type ORDER BY type
        """
        with self._connect() as conn:
            return [tuple(row) for row in conn.execute(query, (run_id,))]  # type: ignore[misc]

    def strategy_table(self) -> list[tuple[str, str, int, float | None]]:
        """Mean response per (scenario, strategy) across every saved run."""
        query = """
            SELECT r.scenario, r.strategy, COUNT(DISTINCT r.id) AS runs,
                   AVG(i.arrival_s - i.reported_s) AS mean_response
            FROM runs r JOIN incidents i ON i.run_id = r.id
            GROUP BY r.scenario, r.strategy ORDER BY r.scenario, r.strategy
        """
        with self._connect() as conn:
            return [tuple(row) for row in conn.execute(query)]  # type: ignore[misc]
