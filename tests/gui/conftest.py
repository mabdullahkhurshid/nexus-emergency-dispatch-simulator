"""GUI tests run off-screen so they work on any machine (and in CI)."""

import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Keep the test runs out of the user's real run history.
os.environ["NEXUS_DATA_DIR"] = tempfile.mkdtemp(prefix="nexus-gui-tests-")
