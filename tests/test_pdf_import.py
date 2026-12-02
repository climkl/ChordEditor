"""Generate original PDF charts to test extraction and character anchors."""

from pathlib import Path
import logging
import tempfile
import unittest
from unittest.mock import patch

from chord_editor.domain.document import Chord, Directive, LyricLine
from chord_editor.services import chordpro, pdf_import
from chord_editor.domain.sections import section_blocks
from chord_editor.services.pdf_sections import detect_pdf_heading


def write_pdf(path: Path, pages: list[list[tuple[float, float, int, str]]],
              font: str = "Courier", *, image: bool = False,
              font_descriptor: str | None = None) -> None:
    """Small PDF fixtures need no extra test dependency or committed binaries."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"",
               f"<< /Type /Font /Subtype /Type1 /BaseFont /{font} >>".encode()]
    if font_descriptor is not None:
        objects[2] = (
            "<< /Type /Font /Subtype /Type1 /BaseFont /FixtureFont "
            "/FirstChar 0 /LastChar 255 /Widths [" + "600 " * 256 + "] "
            "/FontDescriptor << /Type /FontDescriptor /FontName /FixtureFont "
            "/Flags 32 /Ascent 800 /Descent -200 " + font_descriptor + " >> >>"
        ).encode()
    page_ids = []
    for rows in pages:
        page_id = len(objects) + 1
        page_ids.append(page_id)
        stream = []
        for x, y, size, text in rows:
            text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream.append(f"BT /F1 {size} Tf 1 0 0 1 {x} {y} Tm ({text}) Tj ET\n".encode())
        if image:
            stream.append(b"q 100 0 0 100 72 72 cm /Im1 Do Q\n")
        data = b"".join(stream)
        resources = "/Font << /F1 3 0 R >>"
        if image:
            resources += f" /XObject << /Im1 {page_id + 2} 0 R >>"
        objects.append((f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                        f"/Resources << {resources} >> /Contents {page_id + 1} 0 R >>").encode())
        objects.append(f"<< /Length {len(data)} >>\nstream\n".encode() + data + b"endstream")
        if image:
            objects.append(b"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 "
                           b"/ColorSpace /DeviceGray /BitsPerComponent 8 /Length 1 >>\nstream\n\xff\nendstream")
    objects[1] = (f"<< /Type /Pages /Count {len(page_ids)} /Kids [" +
                  " ".join(f"{number} 0 R" for number in page_ids) + "] >>").encode()
    result = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(result))
        result.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    start = len(result)
    result.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        result.extend(f"{offset:010} 00000 n \n".encode())
    result.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF".encode())
    path.write_bytes(result)


class PdfImportTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "Original chart.pdf"

    def load(self, pages, **kwargs):
        write_pdf(self.path, pages, **kwargs)
        original = self.path.read_bytes()
        song = pdf_import.import_pdf(self.path)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(chordpro.loads(chordpro.dumps(song)), song)
        return song

    def test_title_sections_key_and_multiple_chords_inside_one_word(self):
        song = self.load([[(72, 750, 20, "Original morning"), (72, 720, 12, "Key: G"),
                           (72, 700, 12, "Verse 1"), (72, 676, 6, "G"),
                           (86.4, 676, 6, "D/F#"), (115.2, 676, 6, "Am7"),
                           (72, 660, 12, "Singing")]])
        self.assertEqual(song.lines[:3], [Directive("{title: Original morning}"),
                                         Directive("{key: G}"), Directive("{comment: Verse 1}")])
        self.assertEqual(song.lines[3], LyricLine("Singing", [Chord(0, "G"), Chord(2, "D/F#"), Chord(6, "Am7")]))

    def test_missing_font_bbox_imports_text_and_anchors_without_warning(self):
        with self.assertNoLogs("pdfminer.pdffont", level="WARNING"):
            song = self.load([[(72, 696, 6, "C"), (86.4, 696, 6, "G"),
                               (72, 680, 12, "Singing")]], font_descriptor="")
        self.assertEqual(song.lines[1], LyricLine("Singing", [Chord(0, "C"), Chord(2, "G")]))

    def test_malformed_font_bbox_warning_remains_visible(self):
        with self.assertLogs("pdfminer.pdffont", level="WARNING") as logs:
            self.load([[(72, 680, 12, "Original lyric")]],
                      font_descriptor="/FontBBox [0 1 2]")
        self.assertTrue(any("[0, 1, 2] cannot be parsed as 4 floats" in message
                            for message in logs.output))

    def test_failed_import_restores_missing_font_bbox_warning(self):
        logger = logging.getLogger("pdfminer.pdffont")
        filters = list(logger.filters)
        write_pdf(self.path, [[(72, 680, 12, "Original lyric")]])
        with patch.object(pdf_import, "_page_regions", side_effect=ValueError("Failed extraction")):
            with self.assertRaisesRegex(ValueError, "Failed extraction"):
                pdf_import.import_pdf(self.path)
        self.assertEqual(logger.filters, filters)

    def test_proportional_character_positions_and_end_boundary(self):
        song = self.load([[(85.992, 696, 12, "C"), (72, 680, 12, "Wiii"),
                           (91.32, 656, 12, "G"), (72, 640, 12, "Wiii")]], font="Helvetica")
        self.assertEqual(song.lines[1], LyricLine("Wiii", [Chord(2, "C")]))
        self.assertEqual(song.lines[2], LyricLine("Wiii", [Chord(4, "G")]))

    def test_chords_at_the_same_boundary_preserve_order(self):
        song = self.load([[(72, 744, 6, "C"), (84, 744, 6, "G"),
                           (72, 700, 50, "Wide")]], font="Helvetica")
        self.assertEqual(song.lines[1], LyricLine("Wide", [Chord(0, "C"), Chord(0, "G")]))

    def test_spaces_and_literal_brackets_keep_character_offsets(self):
        song = self.load([[(122.4, 696, 6, "F#m7/C#"), (72, 680, 12, "Sing [loud]")]])
        self.assertEqual(song.lines[1], LyricLine("Sing [loud]", [Chord(7, "F#m7/C#")]))

    def test_instrumental_chords_never_cross_pages_or_sections(self):
        song = self.load([[(72, 720, 12, "Intro"), (72, 700, 12, "C G Am F"),
                           (72, 670, 12, "Verse 1"), (72, 650, 12, "D")],
                          [(72, 740, 12, "Sing together")]])
        self.assertEqual(song.lines[2], LyricLine("", [Chord(0, symbol) for symbol in ("C", "G", "Am", "F")]))
        self.assertEqual(song.lines[4], LyricLine("", [Chord(0, "D")]))
        self.assertEqual(song.lines[-1], LyricLine("Sing together"))

    def test_large_gap_and_credits_do_not_receive_chords(self):
        song = self.load([[(72, 720, 12, "C"), (72, 600, 12, "Written by someone"),
                           (72, 580, 12, "G"), (72, 564, 12, "CCLI Song No. 12345")]])
        self.assertEqual(song.lines[1], LyricLine("", [Chord(0, "C")]))
        self.assertEqual(song.lines[2].text, "Written by someone")
        self.assertEqual(song.lines[3], LyricLine("", [Chord(0, "G")]))
        self.assertEqual(song.footer, "CCLI Song No. 12345")
        self.assertEqual(song.description, "")
        self.assertFalse(any(isinstance(line, LyricLine) and 'CCLI' in line.text for line in song.lines))

    def test_slightly_overlapping_font_boxes_pair_chords_with_lyrics(self):
        for separation in (11.75, 11.5, 10):
            with self.subTest(separation=separation):
                song = self.load([[(72, 730, 12, 'VERSE 3'),
                                   (72, 700, 12, 'C'), (115.2, 700, 12, 'G/B'),
                                   (158.4, 700, 12, 'Am7'), (187.2, 700, 12, 'F'),
                                   (72, 700 - separation, 12, 'Singing together')]])
                self.assertEqual(song.lines[2:], [LyricLine('Singing together', [
                    Chord(0, 'C'), Chord(6, 'G/B'), Chord(12, 'Am7'), Chord(16, 'F')])])

    def test_substantially_overlapping_font_boxes_remain_separate(self):
        song = self.load([[(72, 730, 12, 'VERSE 3'),
                           (72, 700, 12, 'C'), (72, 692, 12, 'Singing together')]])
        self.assertEqual(song.lines[2:], [LyricLine('', [Chord(0, 'C')]),
                                         LyricLine('Singing together')])

    def test_unknown_rows_and_invalid_key_survive_as_literal_text(self):
        song = self.load([[(72, 720, 12, "[notes] {keep} #literal"),
                           (72, 700, 12, "C mystery G"), (72, 680, 12, "Key: unknown")]])
        self.assertEqual([line.text for line in song.lines[1:]],
                         ["[notes] {keep} #literal", "C mystery G"])
        self.assertEqual(song.description, "Key: unknown")
        self.assertTrue(all(not line.chords for line in song.lines[1:]))

    def test_mixed_text_and_image_only_pages_fail_without_partial_import(self):
        write_pdf(self.path, [[(72, 720, 12, "Some lyrics")], []], image=True)
        with self.assertRaisesRegex(ValueError, "Page 2.*OCR"):
            pdf_import.import_pdf(self.path)

    def test_empty_pdf_and_damaged_pdf_have_readable_errors(self):
        write_pdf(self.path, [[]])
        with self.assertRaisesRegex(ValueError, "no selectable text"):
            pdf_import.import_pdf(self.path)
        self.path.write_bytes(b"not a PDF")
        with self.assertRaisesRegex(ValueError, "could not be read"):
            pdf_import.import_pdf(self.path)

    def test_missing_pdf_does_not_hide_file_error(self):
        with self.assertRaises(FileNotFoundError):
            pdf_import.import_pdf(self.path)

    def test_obvious_two_column_layout_is_rejected(self):
        rows = [(x, y, 12, text) for y in (720, 700, 680)
                for x, text in ((72, "Sing here"), (340, "Other verse"))]
        write_pdf(self.path, [rows])
        with self.assertRaisesRegex(ValueError, "multiple columns"):
            pdf_import.import_pdf(self.path)

    def test_blank_page_does_not_prevent_title_detection(self):
        song = self.load([[], [(72, 720, 20, "Morning"), (72, 680, 12, "Verse 1"),
                               (72, 660, 12, "Sing together")]])
        self.assertEqual(song.lines[0], Directive("{title: Morning}"))

    def test_top_right_title_and_page_number_are_not_song_content(self):
        for header in ['Original chart - 2', 'Original chart - Page 2',
                       '2', 'Page 2', '2 / 3', 'Page 2 of 3']:
            with self.subTest(header=header):
                song = self.load([[(400, 765, 10, header),
                                   (40, 730, 12, 'CHORUS 2'),
                                   (40, 710, 9, 'Gm'),
                                   (40, 694, 12, 'Original chorus lyric')]], font='Helvetica')
                self.assertEqual(song.lines, [Directive('{title: Original chart}'),
                                              Directive('{comment: CHORUS 2}'),
                                              LyricLine('Original chorus lyric', [Chord(0, 'Gm')])])
                self.assertEqual(song.description, '')
                self.assertEqual(song.footer, '')

    def test_continuation_header_is_removed_before_both_columns(self):
        song = self.load([[(40, 750, 20, 'Original song'),
                           (40, 700, 12, 'VERSE 1'), (40, 680, 12, 'First lyric')],
                          [(400, 765, 10, 'Original song - 2'),
                           (40, 730, 12, 'CHORUS 2'), (330, 730, 12, 'BRIDGE'),
                           (40, 710, 9, 'C'), (330, 710, 9, 'G'),
                           (40, 694, 12, 'Left lyric'), (330, 694, 12, 'Right lyric')]],
                         font='Helvetica')
        self.assertEqual(song.lines[0], Directive('{title: Original song}'))
        self.assertEqual([line for line in song.lines if isinstance(line, LyricLine)],
                         [LyricLine('First lyric'), LyricLine('Left lyric', [Chord(0, 'C')]),
                          LyricLine('Right lyric', [Chord(0, 'G')])])
        self.assertEqual(song.description, '')
        self.assertEqual(song.footer, '')

    def test_numbered_title_and_body_text_are_preserved(self):
        song = self.load([[(40, 765, 20, 'Original song - 2'),
                           (40, 730, 12, 'VERSE 1'),
                           (330, 710, 12, 'Original lyric - 2'),
                           (330, 690, 12, '2')]], font='Helvetica')
        self.assertEqual(song.lines[0], Directive('{title: Original song - 2}'))
        self.assertEqual(song.lines[2:], [LyricLine('Original lyric - 2'), LyricLine('2')])
        song = self.load([[(330, 765, 12, 'Sing together'),
                           (330, 745, 12, 'Original lyric')]], font='Helvetica')
        self.assertEqual(song.lines[1:], [LyricLine('Sing together'), LyricLine('Original lyric')])

    def test_higher_right_column_continues_left_chorus_after_previous_page_verse(self):
        song = self.load([[(40, 750, 20, 'Original song'),
                           (40, 700, 12, 'VERSE 2'), (40, 680, 12, 'Previous page verse')],
                          [(450, 780, 9, 'Original song - 2'),
                           (40, 740, 12, 'CHORUS 2'),
                           (40, 720, 9, 'Eb'), (40, 704, 12, 'Left chorus begins'),
                           (40, 680, 12, 'Left chorus finishes'),
                           (330, 758, 9, 'Gm'), (360, 758, 9, 'F(4)'),
                           (330, 741, 12, 'Right chorus continues'),
                           (330, 700, 9, 'Bb'), (330, 684, 12, 'Right chorus finishes'),
                           (330, 620, 12, 'ENDING'), (330, 600, 12, 'Last lyric')]],
                         font='Helvetica')
        verse, chorus, ending = section_blocks(song)
        self.assertEqual([verse.name, chorus.name, ending.name], ['VERSE 2', 'CHORUS 2', 'ENDING'])
        self.assertEqual([line for _, line in verse.rows], [LyricLine('Previous page verse')])
        self.assertEqual([line.text for _, line in chorus.rows],
                         ['Left chorus begins', 'Left chorus finishes',
                          'Right chorus continues', 'Right chorus finishes'])
        self.assertEqual(chorus.rows[2][1].chords, [Chord(0, 'Gm'), Chord(6, 'F(4)')])
        self.assertEqual(chorus.rows[3][1].chords, [Chord(0, 'Bb')])
        self.assertEqual([line for _, line in ending.rows], [LyricLine('Last lyric')])
        self.assertEqual(song.description, '')
        self.assertEqual(song.footer, '')

    def test_two_columns_map_each_printed_header_and_its_own_content(self):
        # Mirror the geometry of the supplied SongSelect example using original
        # text: shared page matter, simultaneous/staggered headings, then footer.
        rows = [(40, 750, 20, 'Original chart'), (40, 725, 8, 'Original writer'),
                (40, 690, 10, 'VERSE 1'), (320, 690, 10, 'CHORUS 2'),
                (40, 670, 9, 'C'), (320, 667, 9, 'G'),
                (40, 654, 10, 'First verse line'), (320, 651, 10, 'Second chorus line'),
                (40, 610, 10, 'CHORUS 1'), (40, 590, 10, 'First chorus line'),
                (320, 600, 10, 'INSTRUMENTAL'), (320, 580, 10, '| G | F |'),
                (40, 550, 10, 'TURNAROUND'), (40, 530, 10, '| C | C/F |'),
                (320, 540, 10, 'BRIDGE'), (320, 520, 10, 'Bridge lyric'),
                (40, 480, 10, 'VERSE 2'), (40, 460, 10, 'Second verse line'),
                (320, 480, 10, 'ENDING'), (320, 460, 10, 'Last lyric'),
                (250, 100, 8, 'CCLI Song No. 12345'),
                (40, 85, 8, 'Copyright details spanning the width of this original chart remain once')]
        song = self.load([rows], font='Helvetica')
        self.assertEqual(song.lines[0], Directive('{title: Original chart}'))
        blocks = [block for block in section_blocks(song) if block.header_index is not None]
        self.assertEqual([block.name for block in blocks],
                         ['VERSE 1', 'CHORUS 1', 'TURNAROUND', 'VERSE 2',
                          'CHORUS 2', 'INSTRUMENTAL', 'BRIDGE', 'ENDING'])
        for block, expected in zip(blocks, ['First verse line', 'First chorus line', '| C | C/F |',
                                           'Second verse line', 'Second chorus line', '| G | F |',
                                           'Bridge lyric', 'Last lyric']):
            lyrics = [line for _, line in block.rows if isinstance(line, LyricLine) and line.text]
            actual = ' '.join(item if isinstance(item, str) else item.symbol for item in lyrics[0].chord_only_tokens()) if lyrics[0].is_chord_only else lyrics[0].text
            self.assertEqual(actual, expected)
        self.assertEqual(blocks[0].rows[0][1].chords, [Chord(0, 'C')])
        self.assertEqual(blocks[4].rows[0][1].chords, [Chord(0, 'G')])
        text = [line.text for line in song.lines if isinstance(line, LyricLine)]
        notes = song.description.split('\n')
        self.assertEqual(notes.count('Original writer'), 1)
        footer = song.footer.split('\n')
        self.assertEqual(footer.count('CCLI Song No. 12345'), 1)
        self.assertEqual(footer.count('Copyright details spanning the width of this original chart remain once'), 1)
        self.assertNotIn('CCLI Song No. 12345', notes)
        self.assertNotIn('Original writer', text)
        self.assertNotIn('CCLI Song No. 12345', text)
        self.assertNotIn('VERSE 1 CHORUS 2', text)

    def test_chords_never_attach_across_column_boundaries(self):
        song = self.load([[(40, 700, 12, 'VERSE 1'), (330, 700, 12, 'CHORUS 1'),
                           (40, 680, 12, 'C'), (330, 680, 12, 'Other column lyric')]])
        verse = next(block for block in section_blocks(song) if block.name == 'VERSE 1')
        chorus = next(block for block in section_blocks(song) if block.name == 'CHORUS 1')
        self.assertEqual(verse.rows[0][1], LyricLine('', [Chord(0, 'C')]))
        self.assertEqual(chorus.rows[0][1], LyricLine('Other column lyric'))

    def test_pdf_section_labels_require_whole_rows(self):
        for text, expected in [('VERSE1', 'VERSE 1'), ('CHORUS2', 'CHORUS 2'),
                               ('[INSTRUMENTAL]', 'INSTRUMENTAL'), ('TURNAROUND', 'TURNAROUND'),
                               ('(Bridge 2)', 'Bridge 2'), ('PRE - CHORUS 1', 'PRE-CHORUS 1'),
                               ('POST CHORUS', 'POST-CHORUS'), ('SOLO', 'SOLO'),
                               ('[pre chorus2]', 'pre-chorus 2'), ('ChOrUs 2', 'ChOrUs 2')]:
            with self.subTest(text=text):
                self.assertEqual(detect_pdf_heading(text), expected)
        for text in ['Sing the chorus again', 'Instrumental music fills the room',
                     'Bridge over water', 'VERSE 1 CHORUS 2', 'TURNAROUND G D']:
            with self.subTest(text=text):
                self.assertIsNone(detect_pdf_heading(text))

    def test_instrumental_and_turnaround_map_in_a_single_column_too(self):
        song = self.load([[(40, 700, 12, 'TURNAROUND'), (40, 680, 12, '| C | F |'),
                           (40, 650, 12, 'INSTRUMENTAL'), (40, 630, 12, '| G | C |')]])
        blocks = section_blocks(song)
        self.assertEqual([block.name for block in blocks], ['TURNAROUND', 'INSTRUMENTAL'])
        self.assertEqual(blocks[0].rows[0][1], LyricLine('|  |  |', [Chord(2, 'C'), Chord(5, 'F')]))
        self.assertEqual(blocks[1].rows[0][1], LyricLine('|  |  |', [Chord(2, 'G'), Chord(5, 'C')]))

    def test_dotted_instrumental_imports_as_chord_only_line(self):
        for text in ['| Bb . Bb2sus Bb | Bb . Bb2sus Bb |',
                     '|Bb.Bb2sus Bb|Bb.Bb2sus Bb|',
                     'Bb . Bb2sus Bb Bb . Bb2sus Bb']:
            with self.subTest(text=text):
                song = self.load([[(72, 720, 12, 'INTRO'), (72, 700, 12, text),
                                   (72, 684, 12, 'Original lyric.')]])
                line = song.lines[2]
                self.assertTrue(line.is_chord_only)
                self.assertNotIn('.', line.text)
                self.assertEqual([chord.symbol for chord in line.chords],
                                 ['Bb', 'Bb2sus', 'Bb', 'Bb', 'Bb2sus', 'Bb'])
                self.assertEqual(line.text.count('|'), text.count('|'))
                self.assertEqual(song.lines[3], LyricLine('Original lyric.'))

    def test_dots_in_lyrics_and_unknown_chart_rows_are_preserved(self):
        for text in ['Sing . softly.', '| C . mystery G |', '...']:
            with self.subTest(text=text):
                song = self.load([[(72, 720, 12, 'INTRO'), (72, 700, 12, text)]])
                self.assertEqual(song.lines[2], LyricLine(text))

    def test_preamble_and_footer_become_separate_plain_text_fields(self):
        song = self.load([[(40, 750, 20, 'Original song'),
                           (40, 725, 9, 'Original writer | Guest writer'),
                           (40, 708, 9, 'Key - C | Tempo - 53 | Time - 6/8'),
                           (40, 680, 12, 'VERSE 1'), (40, 660, 12, 'C'),
                           (40, 644, 12, 'Unaccompanied words also belong here'),
                           (40, 620, 12, 'A lyric with no chord above it'),
                           (40, 100, 9, 'CCLI Song No. 12345'),
                           (40, 85, 9, 'For use solely under the original terms')]])
        self.assertEqual(song.description.split('\n'),
                         ['Original writer | Guest writer', 'Key - C | Tempo - 53 | Time - 6/8'])
        self.assertEqual(song.footer.split('\n'),
                         ['CCLI Song No. 12345', 'For use solely under the original terms'])
        self.assertIn(Directive('{key: C}'), song.lines)
        blocks = section_blocks(song)
        self.assertEqual([block.name for block in blocks], ['VERSE 1'])
        lyrics = [line for line in song.lines if isinstance(line, LyricLine)]
        self.assertEqual([line.text for line in lyrics],
                         ['Unaccompanied words also belong here', 'A lyric with no chord above it'])
        self.assertEqual(lyrics[0].chords, [Chord(0, 'C')])

    def test_chord_row_with_trailing_instruction_maps_onto_following_lyric(self):
        song = self.load([[(72, 730, 12, 'Bridge'),
                           (72, 696, 9, 'G(4)'), (136.8, 696, 9, 'F2'), (216, 696, 9, 'C'),
                           (270, 696, 9, '(To Ch.2)'), (72, 680, 12, 'Original words sing together')]])
        block = section_blocks(song)[0]
        self.assertEqual(block.name, 'Bridge')
        self.assertEqual([line for _, line in block.rows],
                         [LyricLine('Original words sing together', [Chord(0, 'G(4)'), Chord(9, 'F2'), Chord(20, 'C')]),
                          LyricLine('(To Ch.2)')])
        self.assertFalse(any(isinstance(line, LyricLine) and not line.text and not line.chords for line in song.lines))

    def test_unpaired_annotated_chords_keep_symbols_and_instruction_separate(self):
        song = self.load([[(72, 740, 12, 'INTRO'), (72, 710, 9, 'C'), (100, 710, 9, 'G/B'),
                           (160, 710, 9, '(repeat 2x)'), (72, 690, 12, 'CHORUS'),
                           (72, 670, 12, 'Original lyric')]])
        block = section_blocks(song)[0]
        self.assertEqual([line for _, line in block.rows],
                         [LyricLine('', [Chord(0, 'C'), Chord(0, 'G/B')]),
                          LyricLine('(repeat 2x)')])

    def test_unknown_or_incomplete_mixed_rows_remain_literal(self):
        for text in ['G mystery C (To Ch.2)', 'G F2 C (To Ch.2', '(To Ch.2)']:
            with self.subTest(text=text):
                song = self.load([[(72, 700, 12, 'BRIDGE'), (72, 680, 12, text),
                                   (72, 660, 12, 'Original lyric')]])
                lyrics = [line for line in song.lines if isinstance(line, LyricLine)]
                self.assertEqual(lyrics[0], LyricLine(text))
                self.assertEqual(lyrics[1], LyricLine('Original lyric'))

    def test_ending_notes_surround_chords_without_changing_their_anchors(self):
        for label, ending in [('1st Ending', 'To Verse 2'), ('2nd Ending', 'Last time')]:
            with self.subTest(label=label):
                song = self.load([[(72, 730, 12, 'CHORUS'),
                                   (72, 700, 9, f'({label})'),
                                   (150, 700, 9, 'F#m'), (180, 700, 9, 'Bsus'),
                                   (210, 700, 9, 'B'), (240, 700, 9, 'E'),
                                   (270, 700, 9, 'A/E'), (300, 700, 9, 'E'),
                                   (330, 700, 9, 'A/E'), (370, 700, 9, f'({ending})'),
                                   (150, 684, 12, 'Original ending words continue')]])
                line, notes = song.lines[2:]
                self.assertEqual(line, LyricLine('Original ending words continue', [
                    Chord(0, 'F#m'), Chord(4, 'Bsus'), Chord(8, 'B'),
                    Chord(12, 'E'), Chord(17, 'A/E'), Chord(21, 'E'), Chord(25, 'A/E')]))
                self.assertEqual(notes, LyricLine(f'({label}) ({ending})'))
                restored = chordpro.loads(chordpro.dumps(song))
                self.assertEqual(restored.lines, song.lines)

    def test_chord_majority_defers_extra_text_in_printed_order(self):
        song = self.load([[(72, 730, 12, 'INTRO'),
                           (72, 700, 9, 'softly C G (hold A) Am C repeat')]])
        self.assertEqual(song.lines[2:], [
            LyricLine('', [Chord(0, symbol) for symbol in ['C', 'G', 'Am', 'C']]),
            LyricLine('softly (hold A) repeat')])

    def test_ordinary_lyrics_with_chord_names_are_not_split(self):
        for text in ['A voice calls C and G', 'C G Am sing these words together',
                     '(Sing softly)', 'C G Am (unfinished']:
            with self.subTest(text=text):
                song = self.load([[(72, 730, 12, 'VERSE'), (72, 700, 9, text)]])
                self.assertEqual(song.lines[2:], [LyricLine(text)])

    def test_column_and_footer_boundaries_do_not_create_blank_lyric_rows(self):
        song = self.load([[(40, 740, 20, 'Original chart'), (40, 720, 9, 'Written by original writer'),
                           (40, 690, 12, 'VERSE 1'), (330, 690, 12, 'BRIDGE'),
                           (40, 670, 12, 'Left column lyric'), (330, 670, 12, 'Right column lyric'),
                           (200, 100, 9, 'CCLI Song No. 12345')]])
        self.assertEqual([block.name for block in section_blocks(song)], ['VERSE 1', 'BRIDGE'])
        self.assertFalse(any(isinstance(line, LyricLine) and not line.text and not line.chords for line in song.lines))


if __name__ == "__main__":
    unittest.main()
