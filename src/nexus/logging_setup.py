"""Application-wide logging configuration.

Logs go to a rotating file so a long simulation cannot fill the disk.
Project rule (see CODING_STANDARDS.md): log counts and identifiers, never whole
data structures, so the log stays readable and small.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
MAX_LOG_BYTES = 1_000_000
BACKUP_COUNT = 3


def default_log_dir() -> Path:
    """Return the per-user folder used for log files (and created if missing)."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "NEXUS" / "logs"


def configure_logging(
    log_dir: Path | None = None,
    level: int = logging.INFO,
    max_bytes: int = MAX_LOG_BYTES,
) -> Path:
    """Configure the root ``nexus`` logger and return the log file path.

    Calling it again replaces the previous handlers, which keeps tests isolated.
    """
    folder = log_dir or default_log_dir()
    folder.mkdir(parents=True, exist_ok=True)
    log_file = folder / "nexus.log"

    logger = logging.getLogger("nexus")
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    file_handler = RotatingFileHandler(
        log_file, maxBytes=max_bytes, backupCount=BACKUP_COUNT, encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(file_handler)
    logger.setLevel(level)
    logger.propagate = False
    return log_file
