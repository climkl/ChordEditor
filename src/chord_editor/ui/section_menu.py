"""Build the section destination menu from the current song."""

from PySide6.QtWidgets import QMenu

from chord_editor.domain.document import Song
from chord_editor.domain.sections import section_blocks
from chord_editor.domain.smart_apply import lyric_rows


def section_menu(song: Song, source_index: int, parent=None) -> QMenu:
    menu = QMenu(parent)
    destinations = menu.addMenu("Smart Copy Section Chords To")
    blocks = section_blocks(song)
    source_has_chords = any(line.chords for _, line in lyric_rows(blocks[source_index]))
    for index, block in enumerate(blocks):
        if index == source_index:
            continue
        name = block.name
        if sum(item.name == name for item in blocks) > 1:
            name = f"{name} (section {index + 1})"
        action = destinations.addAction(name)
        action.setData(index)
        action.setEnabled(source_has_chords and bool(lyric_rows(block)))
    destinations.setEnabled(source_has_chords and any(action.isEnabled() for action in destinations.actions()))
    if not source_has_chords:
        destinations.setToolTip("Add chords to this section's lyrics first.")
    return menu
