"""Offline vector illustrations for the feature guide."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap

from chord_editor.ui.icons import toolbar_icon


STEPS = {
    'home': (('home', 'Open / import', 'Start on Home'), ('section', 'Song A   |   Song B', 'Each song has a tab'), ('save', 'Your song.cho', 'Save your changes')),
    'sections': (('section', 'Verse 1', 'Click to rename'), ('plus', '+  Lyric line', 'Insert in the gutter'), ('minus', '−  Remove', 'Hover at the right')),
    'move': (('grip', 'Select lines', 'Drag from the gutter'), ('section', 'Hold → drag', 'Move lines or a section'), ('apply', 'Release here', 'Use the insertion line')),
    'music': (('natural', 'Key: C', 'Set the starting key'), ('plus', 'C → D♭', 'Up one semitone'), ('enharmonic', 'F# ↔ Gb', 'Same pitch, new spelling')),
    'source': (('code', '[G]Sing along', 'Edit ChordPro text'), ('apply', 'G', 'Sync to the sheet'), ('save', 'song.cho', 'Save as ChordPro')),
    'export': (('two_columns', '1 or 2 columns', 'Choose your layout'), ('landscape', '60% — 180%', 'Adjust page and scale'), ('export', 'PDF', 'Export what you preview')),
    'shortcuts': (('save', 'Ctrl + S', 'Save this song'), ('undo', 'Ctrl + Z', 'Undo a change'), ('home', 'Alt + Home', 'Keep tabs, go Home')),
}


def guide_diagram(kind: str) -> QPixmap:
    """Draw at double resolution so examples stay crisp on high-DPI screens."""
    pixmap = QPixmap(1280, 344)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(QColor('#edf7f2'))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    if kind == 'chords':
        _chord_example(painter)
    else:
        for index, (icon, example, caption) in enumerate(STEPS[kind]):
            x = 14 + index * 213
            painter.setPen(QPen(QColor('#b6dbca'), 1))
            painter.setBrush(QColor('#ffffff'))
            painter.drawRoundedRect(QRectF(x, 14, 186, 143), 10, 10)
            toolbar_icon(icon).paint(painter, x + 76, 25, 34, 34)
            painter.setPen(QColor('#145b48'))
            painter.setFont(QFont('Noto Sans', 12, QFont.Weight.Bold))
            painter.drawText(QRectF(x + 5, 66, 176, 36), Qt.AlignmentFlag.AlignCenter, example)
            painter.setFont(QFont('Noto Sans', 9))
            painter.setPen(QColor('#47564d'))
            painter.drawText(QRectF(x + 5, 110, 176, 28), Qt.AlignmentFlag.AlignCenter, caption)
            if index < 2:
                _arrow(painter, x + 190, 85, x + 207, 85)
    painter.end()
    return pixmap


def _arrow(painter: QPainter, x: int, y: int, end_x: int, end_y: int):
    painter.setPen(QPen(QColor('#438d6a'), 2))
    painter.drawLine(x, y, end_x, end_y)
    painter.drawLine(end_x - 5, end_y - 5, end_x, end_y)
    painter.drawLine(end_x - 5, end_y + 5, end_x, end_y)


def _chord_example(painter: QPainter):
    painter.setPen(QColor('#145b48'))
    painter.setFont(QFont('Noto Sans', 11, QFont.Weight.Bold))
    painter.drawText(22, 30, 'Place chords above exact characters')
    painter.setFont(QFont('Roboto Mono', 22))
    painter.drawText(36, 84, 'G')
    painter.drawText(112, 84, 'Am')
    painter.setBrush(QColor('#cce8d9'))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(QRectF(34, 103, 19, 34), 3, 3)
    painter.drawRoundedRect(QRectF(110, 103, 19, 34), 3, 3)
    painter.setPen(QPen(QColor('#438d6a'), 1, Qt.PenStyle.DotLine))
    painter.drawLine(QPointF(43, 87), QPointF(43, 102))
    painter.drawLine(QPointF(119, 87), QPointF(119, 102))
    painter.setPen(QColor('#182230'))
    painter.drawText(36, 130, 'Singalong')
    _arrow(painter, 270, 105, 340, 105)
    painter.setFont(QFont('Noto Sans', 11))
    painter.drawText(365, 74, 'Click to type a chord')
    painter.drawText(365, 104, 'Hold and drag to move it')
    painter.drawText(365, 134, 'Enter keeps • Escape cancels')
