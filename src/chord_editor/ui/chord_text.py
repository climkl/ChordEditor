"""Shared chord typography for the sheet, drag feedback, and vector export."""

from html import escape
import re

from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QFontMetricsF, QPainter


def chord_runs(symbol: str) -> list[tuple[str, bool]]:
    """Raise extensions; keep roots, minor quality, and slash bass on baseline."""
    runs: list[tuple[str, bool]] = []
    for token in re.split(r"(\s+)", symbol):
        match = re.fullmatch(
            r"([A-G][#b♯♭]?(?:m(?!aj))?)([A-Za-z0-9#b♯♭+°øΔ(),.-]*)(/[A-G][#b♯♭]?)?", token
        )
        if match and (match[2] == "sus" or any(char.isdigit() for char in match[2])):
            runs.extend(((match[1], False), (match[2], True)))
            if match[3]:
                runs.append((match[3], False))
        elif token:
            runs.append((token, False))
    return runs


def extension_font(font: QFont) -> QFont:
    small = QFont(font)
    if font.pixelSize() > 0:
        small.setPixelSize(max(1, round(font.pixelSize() * 0.72)))
    else:
        small.setPointSizeF(font.pointSizeF() * 0.72)
    return small


def chord_width(symbol: str, font: QFont) -> float:
    metrics = (QFontMetricsF(font), QFontMetricsF(extension_font(font)))
    return sum(metrics[raised].horizontalAdvance(text) for text, raised in chord_runs(symbol))


def draw_chord(painter: QPainter, x: float, baseline: float, symbol: str) -> None:
    font = painter.font()
    small = extension_font(font)
    rise = QFontMetricsF(font).ascent() * 0.32
    painter.save()
    for text, raised in chord_runs(symbol):
        painter.setFont(small if raised else font)
        painter.drawText(QPointF(x, baseline - rise if raised else baseline), text)
        x += QFontMetricsF(painter.font()).horizontalAdvance(text)
    painter.restore()


def chord_html(symbol: str) -> str:
    return "".join(f"<sup>{escape(text)}</sup>" if raised else escape(text)
                   for text, raised in chord_runs(symbol))
