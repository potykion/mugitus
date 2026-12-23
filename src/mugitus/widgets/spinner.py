"""Animated progress-ring spinner for busy buttons."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPaintEvent, QPen, QPixmap
from PySide6.QtWidgets import QPushButton, QWidget


def paint_progress_ring(
    painter: QPainter,
    rect: QRectF,
    *,
    angle: float,
    color: QColor,
    track_color: QColor | None = None,
    pen_width: float = 2.2,
) -> None:
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    inset = pen_width / 2 + 0.5
    ring = rect.adjusted(inset, inset, -inset, -inset)

    track = track_color or QColor(color)
    track.setAlpha(48)
    pen = QPen(track, pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.drawEllipse(ring)

    pen.setColor(color)
    painter.setPen(pen)
    painter.drawArc(ring, int(-angle * 16), -270 * 16)


class ProgressRing(QWidget):
    """Standalone circular indeterminate progress indicator."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        size: int = 16,
        color: str = "#0f766e",
    ) -> None:
        super().__init__(parent)
        self._angle = 0.0
        self._color = QColor(color)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        if not self._timer.isActive():
            self._timer.start()
        self.show()

    def stop(self) -> None:
        self._timer.stop()
        self.hide()
        self._angle = 0.0
        self.update()

    @property
    def running(self) -> bool:
        return self._timer.isActive()

    def _tick(self) -> None:
        self._angle = (self._angle + 8.0) % 360.0
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        paint_progress_ring(
            painter,
            QRectF(self.rect()),
            angle=self._angle,
            color=self._color,
        )
        painter.end()


class ButtonBusySpinner(QObject):
    """Attach an animated progress-ring icon to a QPushButton while busy."""

    def __init__(
        self,
        button: QPushButton,
        *,
        color: str = "#0f766e",
        icon_size: int = 14,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent or button)
        self._button = button
        self._color = QColor(color)
        self._icon_size = icon_size
        self._angle = 0.0
        self._saved_text = ""
        self._saved_min_width = 0
        self._busy = False

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    @property
    def busy(self) -> bool:
        return self._busy

    def start(self, *, keep_text: bool = False) -> None:
        if self._busy:
            return
        self._busy = True
        self._saved_text = self._button.text()
        self._saved_min_width = self._button.minimumWidth()
        if not keep_text:
            # Lock width so clearing the label does not collapse the button.
            # Prefer sizeHint: before show(), width() is often the default 640.
            self._button.setMinimumWidth(
                max(self._button.sizeHint().width(), self._saved_min_width, 28)
            )
            self._button.setText("")
        self._button.setIconSize(QSize(self._icon_size, self._icon_size))
        self._tick()
        self._timer.start()

    def stop(self) -> None:
        if not self._busy:
            return
        self._busy = False
        self._timer.stop()
        self._button.setIcon(QIcon())
        self._button.setText(self._saved_text)
        self._button.setMinimumWidth(self._saved_min_width)
        self._angle = 0.0

    def set_idle_text(self, text: str) -> None:
        """Update label restored when the spinner stops."""
        self._saved_text = text
        if not self._busy:
            self._button.setText(text)

    def set_color(self, color: str) -> None:
        """Recolor the spinner ring (e.g. after a theme switch)."""
        self._color = QColor(color)
        if self._busy:
            self._tick()

    def _tick(self) -> None:
        self._angle = (self._angle + 8.0) % 360.0
        pixmap = QPixmap(self._icon_size, self._icon_size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        paint_progress_ring(
            painter,
            QRectF(0, 0, self._icon_size, self._icon_size),
            angle=self._angle,
            color=self._color,
            pen_width=2.0,
        )
        painter.end()
        self._button.setIcon(QIcon(pixmap))
