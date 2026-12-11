"""Exception hierarchy for NEXUS.

Every error the application raises on purpose derives from ``NexusError`` so the
user interface can catch one type, show ``user_message`` in a dialog and keep
running, while the log keeps the technical detail.
"""

from __future__ import annotations


class NexusError(Exception):
    """Base class for all expected NEXUS errors."""

    def __init__(self, message: str, *, user_message: str | None = None) -> None:
        super().__init__(message)
        # Text that is safe and helpful to show to a non-technical user.
        self.user_message = user_message or message


class ValidationError(NexusError):
    """A value supplied by the user or a file breaks a rule."""


class UnknownRoadError(NexusError):
    """A road (edge) that does not exist in the network was referenced."""


class UnknownNodeError(NexusError):
    """A junction (node) that does not exist in the network was referenced."""


class NoRouteError(NexusError):
    """No open route exists between two junctions."""


class ScenarioError(NexusError):
    """A scenario or city file is missing, corrupt or incomplete."""


class PersistenceError(NexusError):
    """The run-history database could not be read or written."""


class CommandError(NexusError):
    """A user command cannot be applied or undone in the current state."""
