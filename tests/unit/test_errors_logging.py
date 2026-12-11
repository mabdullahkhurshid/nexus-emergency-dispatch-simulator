"""ERR-01, ERR-03, ERR-05: error hierarchy and logging set-up."""

import logging

import pytest

from nexus import errors
from nexus.logging_setup import configure_logging

ALL_ERRORS = [
    errors.ValidationError,
    errors.UnknownRoadError,
    errors.UnknownNodeError,
    errors.NoRouteError,
    errors.ScenarioError,
    errors.PersistenceError,
    errors.CommandError,
]


def test_err01_log_file_created_and_rotates(tmp_path):
    log_file = configure_logging(tmp_path, max_bytes=2_000)
    logger = logging.getLogger("nexus.test")
    for i in range(200):
        logger.info("event %d processed", i)
    assert log_file.exists()
    assert (tmp_path / "nexus.log.1").exists()  # rotation happened


@pytest.mark.parametrize("cls", ALL_ERRORS)
def test_err03_custom_errors_are_nexus_errors_with_user_message(cls):
    err = cls("technical detail", user_message="Friendly text")
    assert isinstance(err, errors.NexusError)
    assert err.user_message == "Friendly text"
    assert cls("only detail").user_message == "only detail"


def test_err05_debug_hidden_at_info(tmp_path):
    log_file = configure_logging(tmp_path, level=logging.INFO)
    logger = logging.getLogger("nexus.test")
    logger.debug("hidden-line")
    logger.info("visible-line")
    for h in logging.getLogger("nexus").handlers:
        h.flush()
    text = log_file.read_text(encoding="utf-8")
    assert "visible-line" in text
    assert "hidden-line" not in text
