"""Export settings, paper preview, and an explicit final PDF export action."""

from pathlib import Path
import re

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QScrollArea, QToolButton, QVBoxLayout, QWidget,
)

from chord_editor.domain.document import Song
from chord_editor.domain.preferences import set_preference
from chord_editor.ui.fonts import FONT_CHOICES, selected_font
from chord_editor.ui.print_layout import ExportOptions, PrintLayout
from chord_editor.ui.icon_choice import IconChoice
from chord_editor.ui.icons import toolbar_icon
from chord_editor.ui.step_slider import StepSlider
from chord_editor.ui.toast import Toast


class ExportPreview(QDialog):
    def __init__(self, song: Song, parent=None):
        super().__init__(parent)
        self.song = song
        saved = ExportOptions.for_song(song)
        self.options_modified = False
        self.setWindowTitle("Preview / Export PDF")
        self.resize(1100, 820)
        self.setMinimumSize(850, 600)
        self.layout_preview = None
        root = QHBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(20)
        sidebar = QWidget()
        sidebar.setFixedWidth(230)
        settings = QVBoxLayout(sidebar)
        settings.setContentsMargins(0, 0, 0, 0)
        self.back_button = QToolButton()
        self.back_button.setObjectName("backButton")
        self.back_button.setIcon(toolbar_icon("back"))
        self.back_button.setIconSize(QSize(23, 23))
        self.back_button.setFixedSize(36, 34)
        self.back_button.setToolTip("Back to editor")
        self.back_button.setAccessibleName("Back to editor")
        self.back_button.clicked.connect(self.reject)
        settings.addWidget(self.back_button, alignment=Qt.AlignmentFlag.AlignLeft)
        settings.addSpacing(12)
        heading = QLabel("Export your song")
        heading.setObjectName("exportHeading")
        settings.addWidget(heading)
        settings.addSpacing(24)
        settings.addWidget(QLabel("Column layout"))
        self.columns = IconChoice([(1, "one_column", "One column"), (2, "two_columns", "Two columns")], 1)
        self.columns.set_value(saved.columns)
        self.columns.setAccessibleName("Export column layout")
        settings.addWidget(self.columns)
        settings.addSpacing(12)
        settings.addWidget(QLabel("Orientation"))
        self.orientation = IconChoice([("portrait", "portrait", "Portrait"), ("landscape", "landscape", "Landscape")], "portrait")
        self.orientation.set_value(saved.orientation)
        settings.addWidget(self.orientation)
        settings.addSpacing(12)
        settings.addWidget(QLabel("Song font"))
        self.font_selector = QComboBox()
        self.font_selector.addItems(FONT_CHOICES)
        self.font_selector.setCurrentText(selected_font(song))
        self.font_selector.setAccessibleName("Song font")
        self.font_selector.setToolTip("Shared with the song editor and saved with the song")
        settings.addWidget(self.font_selector)
        settings.addSpacing(12)
        settings.addWidget(QLabel("Text weight"))
        self.text_weight = QComboBox()
        self.text_weight.addItem("Regular", "regular")
        self.text_weight.addItem("Light", "light")
        self.text_weight.setCurrentIndex(self.text_weight.findData(saved.text_weight))
        self.text_weight.setAccessibleName("Export text weight")
        self.text_weight.setToolTip("Weight for lyrics and credits. Chords and headings stay bold.")
        settings.addWidget(self.text_weight)
        settings.addSpacing(12)
        settings.addWidget(QLabel("Export text scale"))
        self.scale = StepSlider(60, 180, saved.scale, step=5, suffix="%", label="Export scale")
        self.scale.setAccessibleName("Export text scale")
        self.scale.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        settings.addWidget(self.scale)
        settings.addSpacing(12)
        self.include_chords = QCheckBox("Include chords")
        self.include_chords.setChecked(saved.include_chords)
        settings.addWidget(self.include_chords)
        self.include_key = QCheckBox("Include key")
        self.include_key.setChecked(saved.include_key)
        settings.addWidget(self.include_key)
        settings.addSpacing(12)
        settings.addWidget(QLabel("Paper: A4"))
        self.page_count = QLabel()
        settings.addWidget(self.page_count)
        settings.addStretch()
        self.export_status = QLabel()
        self.export_status.setWordWrap(True)
        settings.addWidget(self.export_status)
        self.export_button = QPushButton("Export PDF…")
        self.export_button.setObjectName("exportPrimary")
        self.export_button.setMinimumHeight(46)
        settings.addWidget(self.export_button)
        root.addWidget(sidebar)
        preview_panel = QVBoxLayout()
        preview_toolbar = QHBoxLayout()
        preview_toolbar.addStretch()
        preview_toolbar.addWidget(QLabel("Preview scale"))
        self.preview_scale = StepSlider(50, 250, 120, step=10, suffix="%", label="Preview scale")
        self.preview_scale.setFixedWidth(260)
        self.preview_scale.setToolTip("Enlarge or shrink the preview only. Exported PDF size stays the same.")
        preview_toolbar.addWidget(self.preview_scale)
        preview_panel.addLayout(preview_toolbar)
        self.preview = QScrollArea()
        self.preview.setObjectName("paperPreview")
        self.preview.setWidgetResizable(True)
        preview_panel.addWidget(self.preview, 1)
        root.addLayout(preview_panel, 1)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.setInterval(100)
        self.refresh_timer.timeout.connect(self.refresh_preview)
        self.columns.changed.connect(self.schedule_preview)
        self.orientation.changed.connect(self.schedule_preview)
        self.scale.valueChanged.connect(self.schedule_preview)
        self.include_chords.toggled.connect(self.schedule_preview)
        self.include_key.toggled.connect(self.schedule_preview)
        self.font_selector.currentTextChanged.connect(self.change_font)
        self.text_weight.currentIndexChanged.connect(self.schedule_preview)
        self.preview_scale.valueChanged.connect(self.render_pages)
        self.export_button.clicked.connect(self.export_pdf)
        self.toast = Toast(self)
        self.refresh_preview()

    def options(self):
        return ExportOptions(
            columns=self.columns.value(), scale=self.scale.value(),
            include_chords=self.include_chords.isChecked(),
            orientation=self.orientation.value(), include_key=self.include_key.isChecked(),
            text_weight=self.text_weight.currentData(),
        )

    def schedule_preview(self):
        self.options_modified = True
        self.export_status.clear()
        self.refresh_timer.start()

    def change_font(self, family: str):
        if family == selected_font(self.song):
            return
        set_preference(self.song, "font", family)
        self.schedule_preview()

    def refresh_preview(self):
        try:
            self.layout_preview = PrintLayout(self.song, self.options())
            self.render_pages()
        except (OSError, ValueError) as error:
            self.layout_preview = None
            self.export_button.setEnabled(False)
            self.export_status.setText(str(error))
            return
        self.export_button.setEnabled(True)
        count = len(self.layout_preview.pages)
        self.page_count.setText(f"{count} {'page' if count == 1 else 'pages'}")

    def render_pages(self):
        if self.layout_preview is None:
            return
        pages = QWidget()
        layout = QVBoxLayout(pages)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(20)
        for number in range(len(self.layout_preview.pages)):
            label = QLabel()
            width = round(600 * self.preview_scale.value() / 100)
            label.setPixmap(QPixmap.fromImage(self.layout_preview.page_image(number, width=width)))
            label.setAccessibleName(f"PDF page {number + 1}")
            layout.addWidget(label, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        self.preview.setWidget(pages)

    def export_pdf(self):
        # Apply any pending settings before opening the final save dialog.
        pending = self.refresh_timer.isActive()
        self.refresh_timer.stop()
        if pending or self.layout_preview is None or self.options() != self.layout_preview.options:
            self.refresh_preview()
        if self.layout_preview is None:
            return
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", self.layout_preview.title).strip(" .") or "Song"
        filename, _ = QFileDialog.getSaveFileName(self, "Export song as PDF", name + ".pdf", "PDF document (*.pdf)")
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() != ".pdf":
            path = path.with_suffix(".pdf")
        try:
            self.layout_preview.export_pdf(path)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Could not export PDF", str(error))
            return
        self.export_status.clear()
        self.toast.show_message(f"PDF exported: {path.name}")
