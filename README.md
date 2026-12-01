# ChordEditor

A desktop editor for ChordPro songs with visual chord placement and PDF export.

## Run

From this folder in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e .
.\.venv\Scripts\python -m chord_editor
```

## Chord extensions

Enter chords normally, for example `G(4)`, `F2`, `Am7`, `Cmaj7`, or `Gsus`.
Extensions display as superscript in the visual sheet, drag feedback, and PDF
preview/export. Roots, minor `m`, and slash bass notes stay on the baseline.
Inline editing, Source, and saved ChordPro retain ordinary text such as
`[G(4)]Sing [F2]along`. No special characters or formatting commands are needed.

## PDF preview

Use **Preview scale** above the export preview to zoom from 50% to 250% for
easier reading. This changes only the preview. **Export text scale** controls
the text size and layout in the exported PDF.
Use **Include key** to show or hide the song's key in the preview and PDF.
This setting is saved with the song and is enabled by default.

## Tests

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python -m unittest discover -s tests -v
```
