"""Small vector-style toolbar icons drawn with Qt."""

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QIcon, QIconEngine, QPainter, QPainterPath, QPen, QPixmap


from chord_editor.ui.theme import theme_color


def code_icon() -> QIcon:
    return toolbar_icon("code")


class ToolbarIconEngine(QIconEngine):
    """Draw with current colors even for icons created before a theme switch."""

    def __init__(self, name: str):
        super().__init__()
        self.name = name

    def clone(self):
        return ToolbarIconEngine(self.name)

    def paint(self, painter, rect, mode, state):
        painter.save()
        if mode == QIcon.Mode.Disabled:
            painter.setOpacity(0.4)
        painter.drawPixmap(rect, _toolbar_pixmap(self.name))
        painter.restore()

    def pixmap(self, size, mode, state):
        result = QPixmap(size)
        result.fill(Qt.GlobalColor.transparent)
        painter = QPainter(result)
        self.paint(painter, result.rect(), mode, state)
        painter.end()
        return result


def toolbar_icon(name: str) -> QIcon:
    return QIcon(ToolbarIconEngine(name))


def _toolbar_pixmap(name: str) -> QPixmap:
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(theme_color("#145b48"), 3.5, Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    paths = {
        "moon": [],
        "sun": [[(24, 4), (24, 8)], [(24, 40), (24, 44)], [(4, 24), (8, 24)], [(40, 24), (44, 24)],
                [(10, 10), (13, 13)], [(35, 35), (38, 38)], [(10, 38), (13, 35)], [(35, 13), (38, 10)]],
        "code": [[(15, 14), (5, 24), (15, 34)], [(33, 14), (43, 24), (33, 34)], [(28, 10), (20, 38)]],
        "refresh": [[(31, 8), (39, 16), (39, 5)]],
        "enharmonic": [],
        "flat": [],
        "sharp": [[(18, 7), (15, 41)], [(32, 5), (29, 39)], [(9, 20), (39, 14)], [(8, 32), (38, 26)]],
        "natural": [[(18, 6), (18, 34), (31, 30)], [(31, 42), (31, 14), (18, 18)]],
        "close": [[(13, 13), (35, 35)], [(35, 13), (13, 35)]],
        "home": [[(5, 22), (24, 6), (43, 22)], [(10, 20), (10, 41), (20, 41), (20, 29), (28, 29), (28, 41), (38, 41), (38, 20)]],
        "about": [[(24, 22), (24, 34)], [(24, 14), (24, 15)]],
        "back": [[(22, 8), (6, 24), (22, 40)], [(7, 24), (42, 24)]],
        "portrait": [[(12, 5), (36, 5), (36, 43), (12, 43), (12, 5)]],
        "landscape": [[(5, 12), (43, 12), (43, 36), (5, 36), (5, 12)]],
        "one_column": [[(9, 5), (39, 5), (39, 43), (9, 43), (9, 5)], [(16, 14), (32, 14)], [(16, 22), (32, 22)], [(16, 30), (32, 30)]],
        "two_columns": [[(5, 5), (43, 5), (43, 43), (5, 43), (5, 5)],
                        *[[(x, y), (x + 9, y)] for x in (11, 28) for y in (14, 22, 30)]],
        "save": [[(8, 7), (34, 7), (41, 14), (41, 41), (8, 41), (8, 7)], [(15, 7), (15, 20), (32, 20), (32, 7)], [(16, 41), (16, 29), (33, 29), (33, 41)]],
        "save_as": [[(9, 24), (9, 8), (33, 8), (39, 14), (39, 24)], [(16, 8), (16, 20), (30, 20), (30, 8)], [(11, 41), (16, 30), (33, 25), (37, 30), (20, 41), (11, 41)]],
        "undo": [[(18, 8), (7, 19), (18, 30)], [(8, 19), (29, 19), (36, 24), (40, 33), (37, 40)]],
        "redo": [[(30, 8), (41, 19), (30, 30)], [(40, 19), (19, 19), (12, 24), (8, 33), (11, 40)]],
        "line": [[(7, 12), (40, 12)], [(7, 23), (26, 23)], [(7, 34), (24, 34)], [(35, 26), (35, 42)], [(27, 34), (43, 34)]],
        "section": [[(7, 7), (40, 7), (40, 23)], [(7, 7), (7, 40), (23, 40)], [(7, 17), (40, 17)], [(34, 26), (34, 42)], [(26, 34), (42, 34)]],
        "transpose": [[(15, 7), (15, 40)], [(7, 15), (15, 7), (23, 15)], [(33, 7), (33, 40)], [(25, 32), (33, 40), (41, 32)]],
        "apply": [[(8, 24), (20, 36), (40, 12)]],
        "plus": [[(24, 8), (24, 40)], [(8, 24), (40, 24)]],
        "minus": [[(8, 24), (40, 24)]],
        "export": [[(10, 7), (32, 7), (39, 14), (39, 41), (10, 41), (10, 7)], [(31, 8), (31, 16), (39, 16)],
                   [(16, 30), (33, 30)], [(26, 23), (33, 30), (26, 37)]],
        "grip": [[(x, y), (x + 1, y)] for x in (17, 29) for y in (12, 24, 36)],
    }
    for path in paths[name]:
        for start, end in zip(path, path[1:]):
            painter.drawLine(QPointF(*start), QPointF(*end))
    if name == "sun":
        painter.drawEllipse(QPointF(24, 24), 10, 10)
    if name == "moon":
        moon = QPainterPath(QPointF(29, 6))
        moon.cubicTo(4, 0, 0, 36, 22, 41)
        moon.cubicTo(32, 44, 40, 37, 42, 29)
        moon.cubicTo(25, 37, 17, 19, 29, 6)
        painter.drawPath(moon)
    if name == "about":
        painter.drawEllipse(QPointF(24, 24), 19, 19)
    if name == "refresh":
        arc = QPainterPath()
        arc.arcMoveTo(8, 8, 32, 32, 30)
        arc.arcTo(8, 8, 32, 32, 30, 300)
        painter.drawPath(arc)
    if name in ("enharmonic", "flat"):
        flat = QPainterPath(QPointF(19, 7))
        flat.lineTo(19, 40)
        flat.cubicTo(42, 27, 36, 15, 19, 26)
        painter.drawPath(flat)
    painter.end()
    return pixmap
