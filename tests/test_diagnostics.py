"""Diagnostics survive GUI exceptions and keep native trace files alive."""

import faulthandler
import logging
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from chord_editor.diagnostics import diagnostic_logging


class DiagnosticTests(unittest.TestCase):
    def test_exception_and_native_trace_output_are_persisted(self):
        previous_hook = sys.excepthook
        previous_handlers = list(logging.getLogger("chord_editor").handlers)
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder) / "logs"
            with patch("chord_editor.diagnostics.faulthandler.enable", wraps=faulthandler.enable) as enable, \
                    patch("chord_editor.diagnostics.sys.excepthook") as console_hook:
                with diagnostic_logging(directory):
                    crash_file = enable.call_args.kwargs["file"]
                    self.assertFalse(crash_file.closed)
                    faulthandler.dump_traceback(file=crash_file)
                    try:
                        raise ValueError("key input failure")
                    except ValueError:
                        sys.excepthook(*sys.exc_info())
                    console_hook.assert_called_once()
                self.assertTrue(crash_file.closed)
            self.assertIs(sys.excepthook, previous_hook)
            self.assertEqual(logging.getLogger("chord_editor").handlers, previous_handlers)
            text = (directory / "app.log").read_text(encoding="utf-8")
            self.assertIn("ValueError: key input failure", text)
            self.assertIn("Application started", text)
            self.assertIn("Application stopped", text)
            self.assertIn("test_diagnostics.py", (directory / "crash.log").read_text(encoding="utf-8"))

    def test_unwritable_log_directory_does_not_block_startup(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "file"
            file.write_text("existing", encoding="utf-8")
            with patch("chord_editor.diagnostics.sys.stderr") as stderr:
                with diagnostic_logging(file / "logs"):
                    self.assertIsNotNone(sys.excepthook)
                self.assertTrue(stderr.write.called)
