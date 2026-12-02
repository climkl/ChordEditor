"""First-run sample discovery and persistence."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from chord_editor.services.sample_songs import prepare_samples


class SampleSongsTests(unittest.TestCase):
    def test_copies_only_cho_files_in_name_order_without_overwriting_edits(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "bundled"
            source.mkdir()
            (source / "zebra.cho").write_text("[G]Original", encoding="utf-8")
            (source / "Alpha.cho").write_text("[C]Another", encoding="utf-8")
            (source / "ignored.pdf").touch()
            (source / "directory.cho").mkdir()
            destination = root / "user" / "samples"
            with patch("chord_editor.services.sample_songs.sample_directory", return_value=source):
                paths = prepare_samples(destination)
                self.assertEqual([Path(p).name for p in paths], ["Alpha.cho", "zebra.cho"])
                edited = destination / "zebra.cho"
                edited.write_text("[D]User edit", encoding="utf-8")
                self.assertEqual(prepare_samples(destination), paths)
                self.assertEqual(edited.read_text(encoding="utf-8"), "[D]User edit")
                self.assertEqual((source / "zebra.cho").read_text(encoding="utf-8"), "[G]Original")

    def test_missing_sample_folder_is_an_empty_list(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with patch("chord_editor.services.sample_songs.sample_directory", return_value=root / "missing"):
                self.assertEqual(prepare_samples(root / "user"), [])
            self.assertFalse((root / "user").exists())
