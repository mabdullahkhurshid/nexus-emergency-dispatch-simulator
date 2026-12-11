"""Locate bundled data files both from source and inside the PyInstaller exe."""

from __future__ import annotations

import sys
from pathlib import Path


def data_path(name: str) -> Path:
    """Return the path of a file in the package's ``data`` folder."""
    frozen_root = getattr(sys, "_MEIPASS", None)  # set by PyInstaller at run time
    base = Path(frozen_root) / "nexus" if frozen_root else Path(__file__).resolve().parent
    return base / "data" / name
