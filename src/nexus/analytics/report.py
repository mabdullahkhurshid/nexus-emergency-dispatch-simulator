"""After-action report (self-contained HTML) and CSV export of a run.

Every value placed in the HTML goes through ``html.escape`` so incident notes
typed by the user cannot inject markup. File errors become a
``PersistenceError`` with a message the user can act on (REP-03).
"""

from __future__ import annotations

import csv
import html
import math
from datetime import datetime
from pathlib import Path

from nexus import APP_NAME, __version__
from nexus.analytics.metrics import RunMetrics, summarize
from nexus.domain.models import Severity
from nexus.errors import PersistenceError
from nexus.simulation.engine import SimulationEngine

CSV_COLUMNS = [
    "incident",
    "type",
    "severity",
    "sector",
    "reported",
    "first_arrival",
    "resolved",
    "response_min",
    "units",
]


def _clock(seconds: float | None, start_hour: float) -> str:
    if seconds is None:
        return ""
    total = int(start_hour * 3600 + seconds)
    return f"{total // 3600 % 24:02d}:{total // 60 % 60:02d}:{total % 60:02d}"


def _minutes(seconds: float | None) -> str:
    if seconds is None or math.isnan(seconds):
        return "-"
    return f"{seconds / 60:.1f}"


def incident_rows(engine: SimulationEngine) -> list[dict[str, str]]:
    """One row per incident, in report order."""
    start = engine.network.start_hour
    rows = []
    for inc in sorted(engine.incidents.values(), key=lambda i: i.reported_at):
        units = ", ".join(r.assigned_unit for r in inc.requests if r.assigned_unit)
        rows.append(
            {
                "incident": inc.id,
                "type": inc.title,
                "severity": Severity(inc.severity).label,
                "sector": f"{engine.network.sector_of(inc.node):02d}",
                "reported": _clock(inc.reported_at, start),
                "first_arrival": _clock(inc.first_arrival, start),
                "resolved": _clock(inc.resolved_at, start),
                "response_min": _minutes(inc.response_time_s),
                "units": units,
            }
        )
    return rows


def export_csv(engine: SimulationEngine, path: Path) -> Path:
    """Write the incident table as CSV."""
    rows = incident_rows(engine)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    except OSError as exc:
        raise PersistenceError(
            f"CSV export to {path} failed: {exc}",
            user_message=f"Could not write {path.name}. Choose a folder you can save to.",
        ) from exc
    return path


def html_report(engine: SimulationEngine, *, city: str, scenario: str) -> str:
    """Build the after-action report as one HTML string (inline CSS, no external files)."""
    m: RunMetrics = summarize(engine)
    esc = html.escape
    kpis = [
        ("Incidents", f"{m.incidents}"),
        ("Resolved", f"{m.resolved}"),
        ("Mean response", f"{_minutes(m.mean_response)} min"),
        ("95th percentile", f"{_minutes(m.p95_response)} min"),
        ("Critical mean", f"{_minutes(m.critical_mean)} min"),
        ("Unit utilisation", f"{m.utilisation * 100:.0f}%"),
    ]
    kpi_html = "".join(
        f'<div class="kpi"><b>{esc(v)}</b><span>{esc(k)}</span></div>' for k, v in kpis
    )
    rows = incident_rows(engine)
    head = "".join(f"<th>{esc(c.replace('_', ' '))}</th>" for c in CSV_COLUMNS)
    body = "".join(
        "<tr>" + "".join(f"<td>{esc(r[c])}</td>" for c in CSV_COLUMNS) + "</tr>" for r in rows
    )
    decisions = "".join(
        f"<li><code>{esc(_clock(d.time_s, engine.network.start_hour))}</code> "
        f"<b>{esc(d.incident_id)}</b>: {esc(d.reason)}</li>"
        for d in engine.decisions[-25:]
    )
    generated = datetime.now().strftime("%d %b %Y %H:%M")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{esc(APP_NAME)} after-action report</title>
<style>
body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 32px; color: #1d232a; }}
h1 {{ font-size: 22px; margin: 0 0 4px; }} h2 {{ font-size: 16px; margin-top: 28px; }}
.meta {{ color: #5b6672; margin-bottom: 18px; }}
.kpis {{ display: flex; gap: 12px; flex-wrap: wrap; }}
.kpi {{ border: 1px solid #d6dbe1; border-radius: 6px; padding: 10px 14px; min-width: 120px; }}
.kpi b {{ display: block; font-size: 20px; }} .kpi span {{ color: #5b6672; font-size: 12px; }}
table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
th, td {{ text-align: left; padding: 5px 8px; border-bottom: 1px solid #e3e7ec; }}
th {{ color: #5b6672; font-weight: 600; }}
li {{ margin: 4px 0; font-size: 13px; }}
</style></head><body>
<h1>After-action report</h1>
<div class="meta">{esc(city)} · {esc(scenario)} · {esc(engine.strategy.name)}
 · simulated {_minutes(engine.now)} min · generated {esc(generated)}
 by {esc(APP_NAME)} {esc(__version__)}</div>
<div class="kpis">{kpi_html}</div>
<h2>Incidents</h2>
<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>
<h2>Last dispatch decisions</h2>
<ul>{decisions}</ul>
</body></html>
"""


def export_html(engine: SimulationEngine, path: Path, *, city: str, scenario: str) -> Path:
    """Write the after-action report to ``path``."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html_report(engine, city=city, scenario=scenario), encoding="utf-8")
    except OSError as exc:
        raise PersistenceError(
            f"Report export to {path} failed: {exc}",
            user_message=f"Could not write {path.name}. Choose a folder you can save to.",
        ) from exc
    return path
