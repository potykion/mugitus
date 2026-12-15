"""Monochrome SVG icons rendered at runtime for the repository rows."""

from __future__ import annotations

from functools import cache
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_ICON_DIR = Path(__file__).resolve().parent / "resources" / "icons"
_SUPERSAMPLE = 3


class IconError(RuntimeError):
    """Raised when a bundled SVG asset is missing or invalid."""


@cache
def svg_icon(name: str, color: str, size: int = 16) -> QIcon:
    """Render `resources/icons/<name>.svg` tinted with `color` at a logical `size`."""
    path = _ICON_DIR / f"{name}.svg"
    if not path.is_file():
        raise IconError(f"Icon asset not found: {path}")

    renderer = QSvgRenderer(str(path))
    if not renderer.isValid():
        raise IconError(f"Icon asset is not a valid SVG: {path}")

    pixels = size * _SUPERSAMPLE
    pixmap = QPixmap(pixels, pixels)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        renderer.render(painter, QRectF(0, 0, pixels, pixels))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(pixmap.rect(), QColor(color))
    finally:
        painter.end()

    pixmap.setDevicePixelRatio(float(_SUPERSAMPLE))
    icon = QIcon()
    icon.addPixmap(pixmap)
    return icon
