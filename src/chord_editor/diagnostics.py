"""Persistent Python exceptions and native crash traces for desktop runs."""

from contextlib import contextmanager
from datetime import datetime
import faulthandler
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys


@contextmanager
def diagnostic_logging(directory: Path):
    """Keep the fault-trace file open for the entire Qt event loop."""
    logger = logging.getLogger("chord_editor")
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(directory / "app.log", maxBytes=1_000_000,
                                      backupCount=2, encoding="utf-8")
        try:
            crash_path = directory / "crash.log"
            if crash_path.exists() and crash_path.stat().st_size > 1_000_000:
                crash_path.replace(directory / "crash.previous.log")
            crash_file = crash_path.open("a", encoding="utf-8")
        except OSError:
            handler.close()
            raise
    except OSError as error:
        # A read-only log folder must not prevent editing songs.
        print(f"Could not open ChordEditor diagnostics: {error}", file=sys.stderr)
        yield
        return

    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    previous_level = logger.level
    previous_hook = sys.excepthook
    previous_fault_handler = faulthandler.is_enabled()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    def report_exception(exc_type, value, traceback):
        logger.critical("Unhandled exception", exc_info=(exc_type, value, traceback))
        previous_hook(exc_type, value, traceback)

    try:
        sys.excepthook = report_exception
        faulthandler.enable(file=crash_file, all_threads=True)
        crash_file.write(f"\nSession started {datetime.now().astimezone().isoformat()}\n")
        crash_file.flush()
        logger.info("Application started; Python %s", sys.version)
        yield
    finally:
        logger.info("Application stopped")
        sys.excepthook = previous_hook
        faulthandler.disable()
        if previous_fault_handler:
            faulthandler.enable()
        crash_file.close()
        logger.removeHandler(handler)
        logger.setLevel(previous_level)
        handler.close()
