# ChordEditor

A desktop editor for ChordPro songs with visual chord placement and PDF export.

## Run

From this folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m chord_editor
```

## Sample songs

On first launch, all `.cho` files in `samples/` appear under **Recent songs**.
Installed and portable builds include these songs. The app creates editable
copies in its user data folder, so edits persist between launches. Existing
recent lists, including an intentionally empty list, are preserved.
Add more `.cho` files to `samples/` before building to include them for new users.
When building an executable from an editable install, run
`.\.venv\Scripts\python -m pip install .` first so `--collect-data chord_editor`
can include the packaged samples.

## Appearance

Click the moon icon beside About in the top navigation bar to enable dark mode.
In dark mode, click the sun icon to return to light mode. The choice is remembered
between launches and applies to Home, open song tabs, source editing, and dialogs.
PDF previews and exported PDFs retain their white paper background.

## Fullscreen

Double-click empty space in the top navigation bar or press **F11** to toggle
fullscreen. Press **Escape** to exit; an active chord entry or drag handles
Escape first. Exiting fullscreen restores the previous window state.

## Chord extensions

Enter chords normally, for example `G(4)`, `F2`, `Am7`, `Cmaj7`, or `Gsus`.
Extensions display as superscript in the visual sheet, drag feedback, and PDF
preview/export. Roots, minor `m`, and slash bass notes stay on the baseline.
Inline editing, Source, and saved ChordPro retain ordinary text such as
`[G(4)]Sing [F2]along`. No special characters or formatting commands are needed.

## Smart Copy chords

Right-click a source section (its heading, lyrics, or divider), then choose
**Smart Copy To → destination section**. Chords are copied immediately when the
destination has none. If it already has chords, confirm before replacing chords
on matched lines. Copying is one undoable edit; cancellation leaves it unchanged.

Sung lines are paired in order and chords are mapped to relative word positions,
including positions inside words. Blank lines, directives, and chord-only rows
are skipped. Different line counts use only paired lines; extra destination
lines and lines paired with chordless source lyrics stay unchanged. Placement
is approximate: drag individual chords to adjust phrasing afterward.

## PDF preview

The song font selector includes Inter, Lato, Noto Sans, Noto Serif, Open Sans,
and Source Sans 3. These Google Fonts are bundled with their SIL
Open Font License notices, so they work offline without installing system fonts.
Executable distributions must include the bundled `assets/fonts` folder and its
license notices. Choose a font in the editor toolbar or the export panel's
**Song font** selector. Both controls share the same saved song setting and
apply it to the song editor and PDF export.
Bundled fonts use separate static weight faces so Windows PDF exports preserve
regular lyrics alongside bold chords and headings.

Use **Preview scale** above the export preview to zoom from 50% to 250% for
easier reading. This changes only the preview. **Export text scale** controls
the text size and layout in the exported PDF.
The preview renders the generated PDF, and exporting saves that same document.
Use **Text weight** to choose Regular (400) or Light (300) for PDF lyrics and
credits. Chords, headings, and the title stay bold. New songs and PDF, text, and
Word imports start with Noto Sans and Light export weight. Opened ChordPro files
(`.cho`, `.chopro`, `.chordpro`) retain their settings; songs without
saved weight settings use Regular. This per-song export setting does not change
the editor's text weight.
Use **Include key** to show or hide the song's key in the preview and PDF.
This setting is saved with the song and is enabled by default.

Preview and export use the editor's selected font, including the system font
when **System default** is selected. Chords, section
headings, and the title use bold. At 100% export scale, the PDF uses 11-point
lyrics, 10-point chords, an 18-point title, and compact line spacing.
Chords sit close to their lyrics, with extra space between lyric/chord pairs and
between sections. PDF imports preserve song content rather than the original
page design, logos, or exact spacing.

## Tests

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python -m unittest discover -s tests -v
```
