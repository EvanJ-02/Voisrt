from PySide6.QtWidgets import QWidget
from PySide6.QtCore import QTimer, Qt, QSize
from PySide6.QtGui import QColor, QPainter, QPen


class SpinnerWidget(QWidget):
    def __init__(self, parent=None, diameter: int = 28, line_width: int = 3, color=None):
        super().__init__(parent)
        self._diameter = diameter
        self._line_width = line_width
        self._color = color or QColor("#3B82F6")
        self._angle = 0

        self.setFixedSize(self._diameter, self._diameter)

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def sizeHint(self) -> QSize:
        return QSize(self._diameter, self._diameter)

    def start(self) -> None:
        if not self._timer.isActive():
            self._timer.start()
        self.show()

    def stop(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
        self.hide()

    def _tick(self) -> None:
        self._angle = (self._angle + 20) % 360
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        rect = self.rect().adjusted(
            self._line_width,
            self._line_width,
            -self._line_width,
            -self._line_width,
        )

        pen = QPen(self._color)
        pen.setWidth(self._line_width)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)

        start_angle = int(self._angle * 16)
        span_angle = int(120 * 16)
        painter.drawArc(rect, start_angle, span_angle)
