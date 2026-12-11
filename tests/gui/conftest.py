"""GUI tests run off-screen so they work on any machine (and in CI)."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
