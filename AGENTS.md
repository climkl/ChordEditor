# ChordEditor contributor guide

## Scope
All ChordEditor code, dependencies, examples, and documentation belong in this
folder. This repository hosts other projects; do not reorganize or modify them
as part of ChordEditor work.

## Structure
- `src/chord_editor/domain/`: document types and music rules; standard library only.
- `src/chord_editor/services/`: ChordPro conversion and file operations; no Qt.
- `src/chord_editor/ui/`: PySide6 windows, widgets, and presentation.
- `tests/`: focused domain, round-trip, and editing behavior tests.
- `examples/`: small original songs for manual checks.

Use a single shared Song model for visual and source editing. Chord anchors are
character boundaries, never word IDs or screen coordinates. Multiple chords may
exist inside one word or at the same boundary. Preserve their order.

Each open song owns an independent EditorSession (model, path, dirty state,
history, source buffer, and view state). MainWindow owns Home and tab navigation.
Opening/importing creates a session; Home must never discard or reset sessions.
Scope editor shortcuts to the visible session. Verify session isolation and
save/discard/cancel behavior when changing navigation or document lifecycle.
Chord entry is inline. Commit pending chord drafts before saving, exporting,
switching modes, or checking whether a session can close. Chord dragging must
preserve its symbol, change only the anchor/owning lyric line, and remain undoable.
Use the shared Toast widget for brief feedback instead of modal success dialogs.

Keep files focused on one responsibility. Prefer small functions and explicit
types over speculative frameworks. Keep Qt out of domain and service modules.
Use ChordPro for song files; preserve unsupported directives. Do not silently
discard malformed source or replace it with the last valid preview.

## Development
From this folder, create `.venv`, then install with `python -m pip install -e .`.
Launch with `python -m chord_editor`. Run tests with
`python -m unittest discover -s tests -v`. Run Qt tests headlessly with
`$env:QT_QPA_PLATFORM='offscreen'` in PowerShell when necessary.

Verify anchor movement, multiple chords within a word, source round trips, and
unsaved-change handling when changing editor behavior. Only edit or overwrite
`README.md` when the user explicitly requests a README change. Do not update it
automatically when commands, supported syntax, features, or limitations change.
Preserve existing README content unless the requested change calls for replacing it.
Never commit local
environments, generated PDFs, build output, or personal song libraries.
