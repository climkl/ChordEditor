"""Plain-language feature guide, grouped by the task a musician wants to do."""

from dataclasses import dataclass


@dataclass(frozen=True)
class HelpTopic:
    title: str
    diagram: str
    features: tuple[tuple[str, str], ...]


TOPICS = (
    HelpTopic('Start & song tabs', 'home', (
        ('Open a song', 'Choose Open existing file for ChordPro (.cho, .chopro, .chordpro), or pick a Recent song.'),
        ('Import lyrics', 'Import .txt or .docx as a new song. Your original stays untouched; pictures and formatting are skipped.'),
        ('Song footer', 'At the bottom of the song, click + Add footer for copyright, licensing, or footer notes. Clear it and click away to collapse it. PDF imports separate footer text automatically; exported PDFs repeat the footer at the bottom of each page.'),
        ('Song description', 'Below the title, click + Add description for plain-text notes, credits, or performance instructions. PDF header notes are imported here; copyright and licensing go into the separate footer. Clear it and click away to collapse it.'),
        ('Import a PDF chord chart', 'Choose Import document and a PDF with selectable text. Two clearly separated columns with section headers are read left column first, then right. Review recovered chord positions and retained text, then save as ChordPro. Scans need OCR and are not supported.'),
        ('Automatic headings', 'Import detects headings such as Verse and Chorus. An opening title line becomes the song name.'),
        ('Start from scratch', 'Choose Or start a blank song, then click the title to name it.'),
        ('Keep several songs open', 'Click tabs to switch; drag to reorder. Each keeps its own edits. Home leaves tabs open.'),
        ('Close safely', 'Click × to close a tab. Choose Save, Discard, or Cancel for unsaved changes. Save before exiting; tabs are not restored.'),
    )),
    HelpTopic('Lyrics & sections', 'sections', (
        ('Edit words and headings', 'Click the title, heading, or lyrics and type.'),
        ('Insert a lyric line', 'Hover in the left gutter. Click + where you want a line, including inside empty sections.'),
        ('Add a section', 'Click Add section in the toolbar or between sections. Type the new heading.'),
        ('Remove a line or section', 'Hover and click − beside the row or heading. Its chords go too; Undo restores them.'),
        ('Copy and paste', 'Use Ctrl+X / C / V. For lots of lyrics, paste into Source.'),
    )),
    HelpTopic('Add & move chords', 'chords', (
        ('Place a chord', 'Click above a highlighted character, type G, Am7, or D/F#, then press Enter.'),
        ('Superscript extensions', 'Type G(4), F2, Am7, or Cmaj7 normally. Extensions appear raised in the sheet and PDF; roots, minor m, and slash bass stay on the baseline. Source and saved files keep ordinary chord text.'),
        ('Chords without lyrics', 'Insert a blank row with the usual gutter +, then add a chord above it. The empty lyric field collapses. Hover for + to add another chord, or + lyrics to bring back words.'),
        ('Edit or remove a chord', 'Click a chord to edit. Enter or clicking away saves; Escape cancels. Clear it to remove.'),
        ('Precise placement', 'Put multiple chords within a word or at one position. Hover a chord to see its exact anchor.'),
        ('Drag a chord', 'Hold briefly, drag to a highlighted character on any lyric line, then release. Escape cancels; Undo moves it back.'),
        ('Editing lyrics', 'Chords follow text edits. Undo restores both words and positions.'),
    )),
    HelpTopic('Rearrange a song', 'move', (
        ('Select lyric lines', 'Drag from the blank left gutter across rows. Hold Ctrl to add more.'),
        ('Move selected lines', 'Drag a selected line’s dot grip. Its chords come along. Undo restores the move.'),
        ('Move a whole section', 'Hold its top divider until highlighted. Drag to the green insertion line and release.'),
        ('Scroll or cancel a move', 'Drag near the top or bottom edge to scroll. Escape cancels.'),
    )),
    HelpTopic('Key, transpose & font', 'music', (
        ('Set the key', 'Type G, Bb, Am, or F# minor in Key. This changes the label; Transpose moves the chords.'),
        ('Transpose the whole song', 'Set Key, then click − / +. Each click shifts chords, slash bass notes, and key by one semitone.'),
        ('Switch sharps and flats', 'Click the icon beside Key: F# ↔ Gb. Same pitch, different spelling. Disabled means no alternative.'),
        ('Choose a font', 'Choose System default, Noto Sans, Noto Serif, or Roboto Mono for the sheet and PDF.'),
    )),
    HelpTopic('ChordPro source & saving', 'source', (
        ('Switch to source', 'Click </> for ChordPro text. Valid edits sync automatically with the sheet.'),
        ('Write ChordPro', 'Try [G]Sing along, {title: My song}, {key: G}, or {comment: Chorus}. Put directives on separate lines.'),
        ('Fix incomplete source', 'An inline message marks unfinished markup. Fix it before saving or returning to the sheet; your text stays intact.'),
        ('Save or Save as', 'Save creates a ChordPro file. Save as chooses another path. A tab’s * means unsaved changes.'),
        ('Undo and redo', 'Undo restores visual edits. Source has its own text undo. Each song keeps separate history.'),
        ('Format limits', 'Unsupported full-line directives are kept. Advanced ChordPro is limited; capo/transpose directives are not applied. No autosave.'),
    )),
    HelpTopic('Preview & export PDF', 'export', (
        ('Open the preview', 'Click Preview / Export to see your A4 pages.'),
        ('Arrange the page', 'Pick columns, portrait/landscape, and 60–180% scale. Turn Include chords off for lyrics only.'),
        ('Export the PDF', 'Click Export PDF… and choose a location. The PDF matches the preview. Back closes it.'),
        ('Keep layout settings', 'Save the song to remember its font and export options.'),
    )),
    HelpTopic('Keyboard & quick reference', 'shortcuts', (
        ('Home and files', 'Ctrl+N: new · Ctrl+O: open · Alt+Home: Home · Ctrl+W: close · F1: help.'),
        ('Save', 'Ctrl+S: save · Ctrl+Shift+S: Save as.'),
        ('Undo and text', 'Ctrl+Z: undo · Ctrl+Shift+Z / Ctrl+Y: redo · Ctrl+X / C / V: cut / copy / paste.'),
        ('Chord entry and dragging', 'Enter: keep chord · Escape: cancel entry or drag · Ctrl: add to line selection.'),
        ('Find controls', 'Hover toolbar icons for tips. Click ? for this offline guide.'),
    )),
)
