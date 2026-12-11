"""Panel-level GUI tests."""

from nexus.ui.panels.command_panels import ActivityFeed


def test_d004_clearing_feed_does_not_recurse(qtbot):
    """Regression D-004: our own method must not override Qt's virtual QAbstractItemView.reset."""
    feed = ActivityFeed()
    qtbot.addWidget(feed)
    feed.addItem("x")
    feed.clear()  # Qt's clear() calls the virtual reset() internally
    assert feed.count() == 0
