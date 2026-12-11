"""Start the NEXUS desktop application: ``python -m nexus``."""

from __future__ import annotations

import argparse
import logging
import sys
import traceback
from types import TracebackType

from PySide6.QtWidgets import QApplication, QMessageBox

from nexus import APP_NAME, __version__
from nexus.errors import NexusError
from nexus.logging_setup import configure_logging

log = logging.getLogger("nexus.app")


def handle_exception(
    exc_type: type[BaseException], exc: BaseException, tb: TracebackType | None
) -> None:
    """Log any unhandled error, show a friendly message and keep running (ERR-02)."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc, tb)
        return
    log.error("Unhandled error:\n%s", "".join(traceback.format_exception(exc_type, exc, tb)))
    if isinstance(exc, NexusError):
        text = exc.user_message
    else:
        text = (
            "Something went wrong, but NEXUS is still running.\n\n"
            f"{exc_type.__name__}: {exc}\n\nThe details have been written to the log file."
        )
    if QApplication.instance() is not None:
        QMessageBox.critical(None, APP_NAME, text)


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Read optional start-up choices, e.g. ``NEXUS.exe --city lahore --scenario shortage``."""
    parser = argparse.ArgumentParser(prog="nexus", description=f"{APP_NAME} command centre")
    parser.add_argument("--city", choices=["synthetic", "lahore"], default=None)
    parser.add_argument("--scenario", default=None, help="scenario key, e.g. standard")
    parser.add_argument("--strategy", default=None, help="dispatch version, v1 ... v6")
    args, _unknown = parser.parse_known_args(argv)  # Qt may add its own arguments
    return args


def main() -> int:
    """Create the Qt application and show the main window."""
    args = parse_args(sys.argv[1:])
    log_file = configure_logging()
    log.info("NEXUS %s starting; log file %s", __version__, log_file)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    from nexus.ui import theme
    from nexus.ui.main_window import MainWindow

    app.setStyleSheet(theme.STYLESHEET)
    sys.excepthook = handle_exception
    window = MainWindow()
    controller = window.controller
    try:
        if args.city:
            controller.set_city(args.city)
        if args.scenario:
            controller.set_scenario(args.scenario)
        if args.strategy:
            controller.set_strategy(args.strategy)
    except NexusError as exc:
        log.warning("Ignoring start-up option: %s", exc)
    window.showMaximized()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
