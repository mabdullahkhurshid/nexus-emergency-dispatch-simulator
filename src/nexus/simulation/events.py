"""Events and the time-ordered event queue of the discrete-event simulation.

A discrete-event simulation (Banks et al., 2010) jumps from one event to the
next instead of ticking every second: the clock is set to the time of the
earliest pending event, that event is handled, and handling it may schedule
new events. The queue is our ``BinaryHeap`` keyed by event number with the
event time as priority, so events at the same time come out in the order they
were scheduled - a deterministic tie-break (SIM-02).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from itertools import count

from nexus.algorithms.priority_queue import BinaryHeap


class EventKind(StrEnum):
    """Everything that can happen in the simulated city."""

    INCIDENT_REPORTED = "incident_reported"
    UNIT_ARRIVED = "unit_arrived"
    SERVICE_COMPLETE = "service_complete"
    UNIT_RETURNED = "unit_returned"
    ROAD_CLOSED = "road_closed"
    ROAD_REOPENED = "road_reopened"
    REPOSITION = "reposition"


@dataclass(frozen=True, slots=True)
class Event:
    """A scheduled happening; ``trip_id`` lets stale unit events be ignored."""

    time: float
    kind: EventKind
    subject: str = ""  # incident id or unit id
    trip_id: int = 0
    road: tuple[int, int] | None = None  # for closures


@dataclass
class EventQueue:
    """Min-priority queue of events ordered by time, then scheduling order."""

    _heap: BinaryHeap[int] = field(default_factory=BinaryHeap)
    _events: dict[int, Event] = field(default_factory=dict)
    _ids: count[int] = field(default_factory=count)

    def schedule(self, event: Event) -> None:
        """Add an event."""
        event_id = next(self._ids)
        self._events[event_id] = event
        self._heap.push(event_id, event.time)

    def pop(self) -> Event:
        """Remove and return the earliest event."""
        event_id, _ = self._heap.pop()
        return self._events.pop(event_id)

    def peek_time(self) -> float | None:
        """Return the time of the earliest event, or None if empty."""
        if not self._heap:
            return None
        _, time = self._heap.peek()
        return float(time)

    def __len__(self) -> int:
        return len(self._heap)
