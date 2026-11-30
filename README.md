# ChordEditor

A Python / PySide6 desktop prototype for writing lyrics and placing chord
symbols above character positions, with an optional ChordPro source editor.
This folder is a self-contained project within the multi-project repository.

## Run

On Windows, double-click `Launch Chord Editor.bat` in this folder. It uses the
local `.venv` environment and keeps error messages visible if launching fails.

From this folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m chord_editor
```

Python 3.11 or newer is required. On macOS use `.venv/bin/python` instead.

## Try the prototype

- Click the **?** button at the top right on Home or in the editor (or press
  **F1**) for the offline feature guide. Search or browse eight topics with
  simple explanations and illustrated examples, including chord placement,
  rearranging songs, source editing, shortcuts, and PDF export. Close the guide
  or press Escape to return to your current page.
- The app starts with **Open existing file** (ChordPro) and **Import document**
  (`.pdf` / `.txt` / `.docx`). A smaller **start a blank song** option is also available.
- Opening a ChordPro file keeps its chords and metadata. Importing a document creates
  a new unsaved song in its own tab, using the detected title or filename. Saving creates a
  ChordPro file and leaves the original PDF, text, or Word document untouched.
- Home shows the installed app version at the bottom. The app has no persistent
  status bar; brief action feedback appears as toasts. Returning Home clears the
  recent-file selection. A brief click guard on Home/editor transitions prevents
  double-clicks carrying through to the newly shown page.
- The Home icon returns to the landing page without closing song tabs.
  Select a song tab to resume it, drag tabs to reorder them, or
  close a tab with its ×. Reopening the same file selects its existing tab.
- Each tab keeps its own song, source buffer, view, undo history, and unsaved
  changes. Closing a changed tab or exiting prompts to save/discard/cancel.
  Open tabs are kept during the current app session, not restored after restart.
- TXT import expects UTF-8. DOCX import reads body paragraphs, line breaks, and
  table text in document order; formatting, headers/footers, and images are not
  imported. Legacy `.doc` is not supported.
- PDF import uses pdfplumber locally to recover selectable text from chord charts.
  It recognizes section headings, an obvious opening title,
  standalone `Key: G` metadata, and chord-only rows above lyrics. Chords attach
  to the nearest lyric character boundary; instrumental rows keep ordered
  chords on an empty lyric line. Review chord positions before saving as ChordPro.
  The original PDF stays untouched. Unknown rows, credits, and page headers/footers
  remain literal text for manual cleanup. Printed layout, blank-line spacing,
  pictures, musical notation, and instrumental spacing are not reproduced.
  Chords split across font sizes (such as superscripts) may need manual correction.
  Image-only pages fail the entire import; scans need OCR, which is unsupported.
  Text on mixed text/image pages is imported, but images are not transcribed.
  Two-column charts with recognizable section headers in both columns and a
  clear central gutter are read down the left column, then down the right.
  Shared page headers and copyright/license footers are retained once.
  Instrumental and Turnaround headings are recognized alongside Verse, Chorus,
  Bridge, and Ending; compact labels such as `VERSE1` and `CHORUS2` also map to
  sections. The two-column mapping has been checked against a supplied SongSelect
  export. Other layouts remain experimental; ambiguous columns and rotated text
  are rejected. Use a single-column export when column detection cannot resolve
  the layout.
- Import detects standalone section names, including Verse, Chorus, Pre-Chorus,
  Bridge, Tag, Intro, Outro, Refrain, Interlude, and Ending, with optional numbers.
  Detection ignores capitalization and accepts headings such as `[CHORUS]`.
  Repeated choruses remain separate sections. If a single initial text line comes
  before the first heading, it becomes the title; otherwise the filename is used.
- Open `examples/first_song.cho` to try several chords within one word.
- The visual editor groups lyrics in compact sections separated by horizontal dividers.
  Song content is left aligned. Click a header to
  rename it (suggestions include Verse and Chorus), or edit the song title directly.
- Edit a lyric line; click in the small lane above a character to add a chord.
  Hover above the lyrics to highlight the character where a chord will attach.
  A small unboxed **+** appears above the target character on hover. Chord lanes
  reserve a fixed height, so hovering, editing, and dragging do not shift lyrics.
  Moving across the lane highlights the exact lyric character where clicking
  will anchor the chord, without changing the text selection. Lines with chords
  keep their chord lane visible. Hovering an existing chord highlights its saved
  visible character anchor and shows a dotted connector, even when adjacent chords push
  the label sideways. Highlights skip whitespace and cover whole characters,
  including combining accents. Hover in the **left gutter** to reveal a **+**
  between rows; click it to insert at that position. The first row in each section
  also supports insertion above it. Only one **+** appears at a time, at the
  position nearest the pointer. Hovering the lyrics does not reveal insert controls.
  Hover a lyric row to reveal a **−** at its right edge, or hover a section to
  reveal **−** beside its header. The buttons have **Remove line** and
  **Remove section** tooltips. Hovering the line remove button highlights the
  entire targeted row, including its chords, until the pointer leaves the button.
  Hovering the section remove button highlights its whole section. Both highlights
  have balanced padding and do not shift content.
  Each removes its own row or section, including
  chords and matching section closing directives. Both support undo.
  Controls reserve their space so hovering does not shift content. Right-click
  menus are disabled; use keyboard shortcuts for cut/copy/paste.
- Click an anchor or existing chord to edit directly in a compact inline field.
  The field sizes itself to fit the chord symbol. Enter or clicking away commits;
  Escape cancels. Clear an existing symbol to
  remove it. Saving/exporting also commits an active chord draft.
- Hold a chord briefly to move it to another character, including on a different
  lyric line. A ghost chord label follows the pointer. The destination character
  highlights. Release to place; Escape or dropping outside a lyric row cancels.
  Chord moves support undo and keep the chord symbol unchanged.
- Icon-only **Add section** controls with tooltips appear before, between,
  and after sections. Click one to insert at that boundary; the new heading is
  selected for immediate naming. Insertion supports Undo and keeps existing
  lyrics and chords in their original sections.
  Each row's hover **+** inserts inside
  its section. Empty sections
  have a hover **+** to insert their first lyric line.
- Editor controls include save/save-as, undo/redo, source view, and
  Preview / Export icons with hover tooltips. Tooltips appear only on toolbar
  controls and the hover removal buttons. Transpose uses minus/plus buttons;
  each click moves the chords and displayed key by one semitone and can be undone.
  When Key is set, accidental spelling follows the destination key signature:
  transposing into F uses Bb, and into G uses F#, regardless of direction. Chord
  roots and slash bass notes use the same spelling rules. Major/minor keys and
  explicit key changes are supported. With no valid key set, transposition is
  disabled; clicking the disabled controls shows a toast asking for the key.
  The app does not guess a song key.
  Lyric rows are inserted using the hover
  **+** controls between rows. Open and Import stay on Home.
- Click the **</> code icon** in the Source group to toggle between the
  visual sheet and ChordPro source. The icon stays highlighted in source mode.
  Valid source edits automatically sync after a short typing pause (200 ms).
  There is no Apply button. Incomplete markup stays in the source editor with an
  inline message, then syncs automatically when completed. Saving and switching
  back validate the latest text immediately; cursor position and native source
  undo are retained during automatic updates.
- Transpose all chord symbols by a number of semitones. Slash bass notes move too.
- The plain **Key** text field displays the song's `{key: ...}` metadata. Type
  a major/minor key such as G, Bb, Am, or F# minor. Leave it empty for an
  unspecified key. Editing the field sets the label; Transpose moves both chords
  and key. Source mode, saving, reopening, and undo retain the key.
- The **sharp/flat icon beside Key** shows the current spelling and switches
  enharmonic spelling when clicked. A disabled natural sign means no alternate
  spelling applies. For example,
  F# ↔ Gb. It respells chord roots and slash bass notes without changing pitch,
  quality, lyrics, or anchors. The chosen spellings save directly in ChordPro and
  support undo. The button is disabled when there are no alternate spellings.
- Save as `.cho`, open existing ChordPro, or import `.txt` / `.docx` as literal lyrics.
- **Font** offers System default, Noto Sans, Noto Serif, and Roboto Mono. The three
  bundled fonts include their SIL OFL licenses and work offline without system
  installation. The chosen font applies to the song sheet and PDF output.
- **Preview / Export** opens a separate window with icon toggles for one/two
  columns and portrait/landscape orientation, a minus/slider/plus scale control
  (60–180%), and an Include chords switch. Settings update the paginated A4
  preview. The prominent **Export PDF…** button opens the final save dialog.
  Preview and PDF use the same vector layout, including the title, key, sections,
  chord anchors, wrapping, and page numbers. The top-left Back arrow closes the preview.
- Font and export settings are per song. Closing the preview keeps changed layout
  options in the document; save the `.cho` file to retain them after reopening.
  They use custom `{meta: chordeditor_font ...}` and
  `{meta: chordeditor_export ...}` directives. No proprietary file format is needed.
- Generic text context menus are disabled for the title, section headers, key,
  source, and export controls. Lyric rows retain the **Remove line** menu.
- Brief feedback uses a reusable, automatically dismissing toast. Missing-key
  prompts, saving, PDF export, and enharmonic changes do not open success dialogs.
- Recent songs are listed on Home. Opening or importing another song preserves
  the existing editor sessions.
- Undo/Redo restores visual changes, including chord positions. Source mode
  uses its own text undo history until applied.
- **Ctrl+S** saves the active song and **Ctrl+Z** undoes. **Ctrl+Shift+Z** or
  **Ctrl+Y** redoes; **Ctrl+Shift+S** saves as a new file. Save and undo also work
  when focus is on the tab bar or toolbar. Home has no active song to modify.
- Drag a selection rectangle from the blank left gutter across lyric rows to
  select multiple lines; hold Ctrl to add to the selection. Drag a selected line's
  dot grip to move the selected lines together. Hold the horizontal divider above
  a section for about 0.3 seconds, then drag to move that entire section (header,
  lyrics, and chords). The section highlights when ready; release at the green
  insertion line between sections to place it. Press Escape to cancel. Hover near
  the viewport edge while moving to scroll. Chords
  travel with their lyrics, and all moves can be undone. Moves stay within a song.

## Project layout

```text
ChordEditor/
  AGENTS.md                 Contributor instructions scoped to this project
  pyproject.toml            Package metadata, dependencies, launch command
  examples/                Original sample songs
  src/chord_editor/
    app.py                 QApplication setup
    assets/fonts/          Bundled fonts, licenses, and source checksums
    domain/
      document.py          Song, lyric lines, directives, character anchors
      transposition.py     Chord root and slash-bass transposition
      sections.py          Section recognition and block boundaries
      reordering.py        Lyric and whole-section moves
      enharmonic.py        Alternate chord/key spellings without changing pitch
      metadata.py          Editable song key metadata
      preferences.py       Per-song font and export metadata
    services/
      chordpro.py          Source parsing and serialization
      song_files.py        UTF-8 loading and atomic saving
      text_import.py       Literal TXT and DOCX lyric import
      pdf_import.py        Selectable-text PDF chord chart import
      pdf_sections.py      Printed PDF section label recognition
    ui/
      main_window.py       Home, song tabs, opening/importing, recent files
      editor_session.py    One song's views, saving, history, and dirty state
      editor_toolbar.py    Grouped icon controls with tooltips
      lyric_line.py        Editable lyrics and clickable chord lane
      lyric_row.py         Hover insertion and line removal
      hover_actions.py     Hover minus buttons with stable layout spacing
      navigation_guard.py  Brief click protection during Home/editor transitions
      chord_button.py      Click-to-edit and hold-to-drag chord interaction
      song_sheet.py        Compact section cards, title and header editing
      section_divider.py   Section boundary insertion and hold-to-drag controls
      start_page.py        Opening choices before entering the editor
      theme.py             Shared light palette and widget colors
      icons.py             Qt-drawn toolbar icons
      icon_choice.py       Exclusive icon controls with accessible names
      step_slider.py       Shared minus/slider/plus control
      transpose_control.py Semitone down/up buttons
      fonts.py             Private registration of bundled fonts
      toast.py             Reusable transient feedback
      sheet_drag.py        Drag grips and internal move payloads
      section_divider.py   Hold-to-drag whole-section dividers
      export_preview.py    Export settings, paper preview, and final export action
      print_layout.py      Shared pagination, preview drawing, and PDF output
  tests/                   Domain, format, IO, and UI smoke tests
```

Domain and service code has no dependency on Qt. Both editing modes share the
same song model; screen coordinates are derived from character offsets.

## Prototype boundaries

This is scaffolding for iteration, not a finished layout engine. Visual editing
is one lyric line at a time; use Source for bulk paste and restructuring. Chords
that would overlap are displayed farther to the right; their underlying anchors
are unchanged. Tabs can be reordered, but there are no detached windows or
split panes yet. Export currently uses A4 portrait or landscape; other paper
sizes are follow-up work.

The parser handles inline `[chords]`, complete-line directives, comments, and
escaped literal brackets/braces/backslashes. Unsupported complete-line directives
are preserved verbatim and displayed as source. Section buttons emit `{comment: …}`
headings. Full ChordPro compatibility (including advanced environments, grids,
and inline directives) is not claimed. Whole-song transposition updates chord
symbols and key metadata. Capo and transpose directives
remain preserved without being interpreted.

Selected-region transposition, a library of song cards, and app installers are
follow-up work. PDF import is experimental and supports selectable-text chord
charts in one column or two clearly separated columns with section headers.
OCR and musical notation recognition are not supported.
No server or account is required.

Songs use standard ChordPro rather than a proprietary format. Song metadata can
live in directives (title, artist, key, etc.); recent-file history and application
preferences live separately in Qt settings. No extra document format is required
for the current feature set.

## Check

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

For headless UI checks set `$env:QT_QPA_PLATFORM = 'offscreen'` first.

## Packaging later

The intended Windows deliverable is an `.exe` and the macOS deliverable an `.app`.
Build and test each on its target OS. Packaging configuration will be added once
the prototype's editing workflow is settled.
