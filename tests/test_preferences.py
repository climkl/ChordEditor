import unittest

from chord_editor.domain.preferences import get_preference, set_preference
from chord_editor.domain.sections import section_blocks
from chord_editor.services import chordpro


class PreferenceTests(unittest.TestCase):
    def test_export_and_font_settings_round_trip_without_becoming_lyrics(self):
        song = chordpro.loads("{title: Test}\n{key: C}\n{comment: Verse}\n[C]Sing")
        options = {"columns": 2, "orientation": "landscape", "scale": 125, "include_chords": False}
        set_preference(song, "export", options)
        set_preference(song, "font", "Noto Serif")
        restored = chordpro.loads(chordpro.dumps(song))
        self.assertEqual(get_preference(restored, "export"), options)
        self.assertEqual(get_preference(restored, "font"), "Noto Serif")
        self.assertEqual([block.name for block in section_blocks(restored)], ["Verse"])
        set_preference(restored, "font", "Roboto Mono")
        self.assertEqual(chordpro.dumps(restored).count("chordeditor_font"), 1)

    def test_malformed_app_metadata_is_preserved_and_uses_default(self):
        source = "{meta: chordeditor_export invalid-json}\n[C]Sing"
        song = chordpro.loads(source)
        self.assertEqual(get_preference(song, "export", {}), {})
        self.assertEqual(chordpro.dumps(song), source)
