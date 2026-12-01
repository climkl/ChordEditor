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

Enter chords normally, for example `G(4)`, `F2`, `Am7`, or `Cmaj7`.
Extensions display as superscript in the visual sheet, drag feedback, and PDF
preview/export. Roots, minor `m`, and slash bass notes stay on the baseline.
Inline editing, Source, and saved ChordPro retain ordinary text such as
`[G(4)]Sing [F2]along`. No special characters or formatting commands are needed.

## Tests

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python -m unittest discover -s tests -v
```
