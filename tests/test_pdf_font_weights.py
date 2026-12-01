"""Check embedded font weights with the native Windows font backend.

An offscreen QFont's weight can be correct while Windows PDF embedding aliases
regular and bold variable-font instances to the same bold resource.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PROBE = r'''
import json
from pathlib import Path
import struct
import sys

import pdfplumber
from pdfminer.pdftypes import resolve1
from PySide6.QtWidgets import QApplication
from chord_editor.domain.preferences import set_preference
from chord_editor.services import chordpro
from chord_editor.ui.fonts import FONT_CHOICES
from chord_editor.ui.print_layout import PrintLayout, ExportOptions

app = QApplication([])
results = {}
for family in FONT_CHOICES:
    if family == "System default":
        continue
    song = chordpro.loads("{title: BOLD TITLE}\n{c: VERSE}\n[C]xyzxyz")
    song.description = "credits"
    set_preference(song, "font", family)
    path = Path(sys.argv[1]) / (family + ".pdf")
    PrintLayout(song, ExportOptions(text_weight=sys.argv[2])).export_pdf(path)
    with pdfplumber.open(path) as document:
        page = document.pages[0]
        weights = {}
        for reference in page.page_obj.resources["Font"].values():
            font = resolve1(reference)
            descendant = resolve1(font["DescendantFonts"][0])
            descriptor = resolve1(descendant["FontDescriptor"])
            data = resolve1(descriptor["FontFile2"]).get_data()
            count = struct.unpack_from(">H", data, 4)[0]
            for index in range(count):
                tag, _, offset, _ = struct.unpack_from(">4sIII", data, 12 + index * 16)
                if tag == b"OS/2":
                    weights[font["BaseFont"].name] = struct.unpack_from(">H", data, offset + 4)[0]
                    break
        result = {}
        for label, character in (("lyric", "x"), ("title", "B"), ("chord", "C"), ("credits", "c")):
            char = next(char for char in page.chars if char["text"] == character)
            name = char["fontname"].split("+")[-1]
            result[label] = {"font": name, "weight": weights[name]}
        results[family] = result
print(json.dumps({"platform": app.platformName(), "fonts": results}))
'''


class EmbeddedFontWeightTests(unittest.TestCase):
    def test_regular_and_bold_faces_remain_distinct_in_exported_pdf(self):
        environment = os.environ.copy()
        environment["QT_QPA_PLATFORM"] = "windows" if sys.platform == "win32" else "offscreen"
        for choice, expected_weight in (("regular", 400), ("light", 300)):
            with tempfile.TemporaryDirectory() as folder:
                result = subprocess.run(
                    [sys.executable, "-c", PROBE, folder, choice],
                    cwd=Path(__file__).resolve().parents[1], env=environment,
                    capture_output=True, text=True, timeout=60,
                )
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            if sys.platform == "win32":
                self.assertEqual(report["platform"], "windows")
            for family, faces in report["fonts"].items():
                with self.subTest(family=family, choice=choice):
                    self.assertEqual(faces["lyric"]["weight"], expected_weight)
                    self.assertEqual(faces["credits"]["weight"], expected_weight)
                    self.assertEqual(faces["title"]["weight"], 700)
                    self.assertEqual(faces["chord"]["weight"], 700)
                    self.assertNotEqual(faces["lyric"]["font"], faces["title"]["font"])


if __name__ == "__main__":
    unittest.main()
