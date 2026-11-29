"""Grouped icon controls for one editor session."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout, QWidget

from chord_editor.ui.icons import toolbar_icon
from chord_editor.ui.lyric_line import AnchoredTextEdit
from chord_editor.ui.transpose_control import TransposeControl
from chord_editor.ui.fonts import FONT_CHOICES


class EditorToolbar(QWidget):
    def __init__(self, actions):
        super().__init__()
        outer = QHBoxLayout(self)
        outer.setContentsMargins(24, 16, 24, 16)
        outer.setSpacing(0)
        panel = QFrame()
        panel.setObjectName("editorControls")
        controls = QHBoxLayout(panel)
        controls.setContentsMargins(12, 7, 12, 7)
        controls.setSpacing(12)
        groups = (("Document", ("save", "save_as")), ("History", ("undo", "redo")),
                  ("Insert", ("section",)), ("Transpose", ()), ("Key", ()), ("Font", ()),
                  ("Source", ()), ("Export", ("export",)))
        self.buttons = {}
        for number, (label, names) in enumerate(groups):
            if number:
                divider = QFrame()
                divider.setObjectName("toolbarDivider")
                divider.setFixedSize(1, 36)
                controls.addWidget(divider)
            group = QVBoxLayout()
            group.setSpacing(3)
            caption = QLabel(label)
            caption.setObjectName("toolbarCaption")
            group.addWidget(caption)
            buttons = QHBoxLayout()
            buttons.setSpacing(3)
            for name in names:
                button = QToolButton()
                button.setObjectName("editorTool")
                actions[name].setIcon(toolbar_icon(name))
                button.setDefaultAction(actions[name])
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
                button.setAccessibleName(actions[name].toolTip())
                button.setIconSize(QSize(21, 21))
                button.setFixedSize(32, 29)
                buttons.addWidget(button)
                self.buttons[name] = button
            if label == "Source":
                self.source_toggle = QToolButton()
                self.source_toggle.setObjectName("sourceToggle")
                self.source_toggle.setIcon(toolbar_icon("code"))
                self.source_toggle.setIconSize(QSize(21, 21))
                self.source_toggle.setFixedSize(32, 29)
                self.source_toggle.setCheckable(True)
                self.source_toggle.setAccessibleName("Toggle ChordPro source view")
                buttons.addWidget(self.source_toggle)
            if label == "Transpose":
                self.transpose_control = TransposeControl()
                buttons.addWidget(self.transpose_control)
            if label == "Key":
                self.key_field = AnchoredTextEdit()
                self.key_field.setObjectName("songKey")
                self.key_field.setPlaceholderText("Not set")
                self.key_field.setFixedWidth(80)
                self.key_field.setAccessibleName("Current song key")
                self.key_field.setToolTip("Set the song key; use Transpose to move the chords")
                buttons.addWidget(self.key_field)
                self.enharmonic_button = QToolButton()
                self.enharmonic_button.setObjectName("editorTool")
                self.enharmonic_button.setIcon(toolbar_icon("enharmonic"))
                self.enharmonic_button.setIconSize(QSize(21, 21))
                self.enharmonic_button.setFixedSize(32, 29)
                self.enharmonic_button.setAccessibleName("Switch enharmonic spelling without changing pitch")
                buttons.addWidget(self.enharmonic_button)
            if label == "Font":
                self.font_selector = QComboBox()
                self.font_selector.addItems(FONT_CHOICES)
                self.font_selector.setFixedWidth(136)
                self.font_selector.setAccessibleName("Song font")
                self.font_selector.setToolTip("Font for the song editor and PDF export")
                self.font_selector.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
                buttons.addWidget(self.font_selector)
            group.addLayout(buttons)
            controls.addLayout(group)
        controls.addStretch()
        outer.addWidget(panel)
