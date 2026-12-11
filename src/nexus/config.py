"""Business constants for NEXUS, kept in one place.

Changing a speed, weight or service time is a one-line edit here; no logic file
contains these numbers directly (see CODING_STANDARDS.md, "Constants").
All times are in seconds and all distances in metres unless a name says otherwise.
"""

from __future__ import annotations

from typing import Final

# --------------------------------------------------------------- road network
#: Free-flow emergency-vehicle speed by road class, km/h.
ROAD_SPEED_KMH: Final[dict[str, float]] = {
    "arterial": 60.0,
    "collector": 45.0,
    "local": 30.0,
}
MAX_SPEED_MPS: Final[float] = max(ROAD_SPEED_KMH.values()) / 3.6

#: How strongly each road class feels peak-hour congestion (1.0 = fully).
CONGESTION_SENSITIVITY: Final[dict[str, float]] = {
    "arterial": 1.0,
    "collector": 0.8,
    "local": 0.5,
}

#: Time-of-day congestion bands for Lahore traffic: (start hour, multiplier).
#: Sorted by start hour; looked up with binary search. Every multiplier is
#: >= 1.0, which keeps the A* heuristic admissible.
CONGESTION_BANDS: Final[tuple[tuple[float, float], ...]] = (
    (0.0, 1.0),
    (6.0, 1.2),
    (7.5, 1.8),  # morning peak
    (10.0, 1.3),
    (16.0, 1.9),  # evening peak
    (20.0, 1.4),
    (23.0, 1.1),
)

# --------------------------------------------------------------- incidents
SEVERITY_WEIGHT: Final[dict[str, float]] = {
    "critical": 8.0,
    "high": 4.0,
    "moderate": 2.0,
    "low": 1.0,
}

#: Unit types each incident type needs (one request per entry).
INCIDENT_REQUIREMENTS: Final[dict[str, tuple[str, ...]]] = {
    "medical": ("ambulance",),
    "fire": ("fire_engine", "ambulance"),
    "traffic": ("police", "ambulance"),
    "crime": ("police",),
}

#: The unit type whose arrival counts as the incident's response (first responder).
PRIMARY_UNIT: Final[dict[str, str]] = {
    "medical": "ambulance",
    "fire": "fire_engine",
    "traffic": "ambulance",
    "crime": "police",
}
#: Hungarian: weight multiplier for support (non-primary) requests - fix for D-002.
SUPPORT_WEIGHT_FACTOR: Final[float] = 0.5

#: Mean on-scene service time by incident type, seconds.
SERVICE_TIME_MEAN_S: Final[dict[str, float]] = {
    "medical": 12 * 60.0,
    "fire": 25 * 60.0,
    "traffic": 15 * 60.0,
    "crime": 10 * 60.0,
}
SERVICE_TIME_SPREAD: Final[float] = 0.3  # +/- 30 % uniform variation

INCIDENT_TYPE_PROBABILITY: Final[dict[str, float]] = {
    "medical": 0.45,
    "traffic": 0.25,
    "crime": 0.20,
    "fire": 0.10,
}
SEVERITY_PROBABILITY: Final[dict[str, float]] = {
    "critical": 0.15,
    "high": 0.30,
    "moderate": 0.35,
    "low": 0.20,
}

# --------------------------------------------------------------- dispatch
#: A queued request rises one severity level for every period of this length.
AGING_THRESHOLD_S: Final[float] = 600.0
#: Hungarian: cost of leaving a request unserved this cycle (scaled by weight).
UNSERVED_PENALTY_S: Final[float] = 3600.0
#: Hungarian: cost used for a unit that cannot serve a request.
INELIGIBLE_COST: Final[float] = 1e9
#: Average speed assumed by the straight-line ETA estimate of V1/V2.
STRAIGHT_LINE_SPEED_MPS: Final[float] = 40.0 / 3.6

# --------------------------------------------------------------- simulation
DEFAULT_START_HOUR: Final[float] = 8.0
SIM_SPEED_CHOICES: Final[tuple[int, ...]] = (1, 2, 4, 8, 16, 32, 64)
MIN_SEED: Final[int] = 0
MAX_SEED: Final[int] = 2**31 - 1
