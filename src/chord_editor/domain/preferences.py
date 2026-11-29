"""Per-song application preferences in standard custom ChordPro metadata."""

import json

from chord_editor.domain.document import Directive, Song
from chord_editor.domain.sections import directive_parts


def get_preference(song: Song, name: str, default=None):
    prefix = f"chordeditor_{name} "
    for line in song.lines:
        parts = directive_parts(line.source) if isinstance(line, Directive) else None
        if parts and parts[0] == "meta" and parts[1].startswith(prefix):
            try:
                return json.loads(parts[1][len(prefix):])
            except ValueError:
                return default
    return default


def set_preference(song: Song, name: str, value) -> None:
    prefix = f"chordeditor_{name} "
    directive = Directive("{meta: " + prefix + json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "}")
    for index, line in enumerate(song.lines):
        parts = directive_parts(line.source) if isinstance(line, Directive) else None
        if parts and parts[0] == "meta" and parts[1].startswith(prefix):
            song.lines[index] = directive
            return
    index = 0
    for line in song.lines:
        parts = directive_parts(line.source) if isinstance(line, Directive) else None
        if not parts or parts[0] not in ("title", "t", "key", "meta"):
            break
        index += 1
    song.lines.insert(index, directive)
