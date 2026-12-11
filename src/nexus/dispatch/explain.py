"""Plain-English explanations of dispatch decisions (functional style).

Every function here is *pure*: it builds a string from its arguments and has no
side effects, so the same decision always produces the same explanation and
each sentence can be unit-tested on its own (EX-01 .. EX-04).
"""

from __future__ import annotations

from nexus.domain.models import Request, Severity, UnitType


def fmt_minutes(seconds: float) -> str:
    """Format a duration as minutes to one decimal place, e.g. ``"4.2 min"``."""
    return f"{seconds / 60.0:.1f} min"


def chosen_reason(
    unit_id: str,
    eta_s: float,
    runner_up: tuple[str, float] | None,
    method: str,
) -> str:
    """Explain a choice made by a greedy (nearest-eligible) strategy."""
    text = (
        f"{unit_id} selected: it is available, matches the required unit type and has the "
        f"lowest estimated arrival time ({fmt_minutes(eta_s)}, {method})."
    )
    if runner_up is not None:
        text += f" Next best was {runner_up[0]} at {fmt_minutes(runner_up[1])}."
    return text


def global_reason(
    unit_id: str,
    eta_s: float,
    nearest: tuple[str, float] | None,
    nearest_went_to: tuple[str, Severity] | None,
    saving_s: float,
) -> str:
    """Explain a choice made by the Hungarian (global optimum) strategy."""
    if nearest is None or nearest[0] == unit_id:
        text = (
            f"{unit_id} selected: it is the nearest eligible unit "
            f"({fmt_minutes(eta_s)}) and the global plan agrees."
        )
    else:
        target = (
            f"{nearest_went_to[0]} ({nearest_went_to[1].label})"
            if nearest_went_to
            else "another incident"
        )
        text = (
            f"{unit_id} selected ({fmt_minutes(eta_s)}). The nearest unit, {nearest[0]} "
            f"({fmt_minutes(nearest[1])}), was reserved for {target}."
        )
    if saving_s > 0.5:
        text += (
            f" This plan cuts the severity-weighted response time of this dispatch round "
            f"by {fmt_minutes(saving_s)} compared with nearest-first."
        )
    return text


def waiting_reason(request: Request, position: int) -> str:
    """Explain why a request is still queued (EX-03)."""
    kind = UnitType(request.unit_type).label.lower()
    return (
        f"No {kind} is available or able to reach the scene yet. "
        f"Request queued at position {position}; it will be served as soon as one is free."
    )


def unreachable_reason(request: Request) -> str:
    """Explain that no open road leads to the incident."""
    return (
        f"No open road connects any {UnitType(request.unit_type).label.lower()} to the "
        "incident (road closures). Marked unreachable."
    )


def reroute_reason(unit_id: str, old_eta_s: float, new_eta_s: float) -> str:
    """Explain a re-route caused by a road closure."""
    delay = new_eta_s - old_eta_s
    return (
        f"{unit_id} re-routed around a closed road; new arrival in {fmt_minutes(new_eta_s)} "
        f"({'+' if delay >= 0 else ''}{fmt_minutes(delay)})."
    )
