from PySide6.QtWidgets import QWidget, QLabel
from PySide6.QtCore import Qt, Signal, QRect, QSize, Property, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QPainter, QColor, QFont, QPen, QBrush

class LanguageToggle(QWidget):
    """
    Custom language toggle switch.
    State: Checked (True) = English (EN), Unchecked (False) = Chinese (CN)
    Visuals: Blue background, white square slider.
    """
    toggled = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(60, 24)
        self.setCursor(Qt.PointingHandCursor)
        
        # Internal state
        self._checked = False  # False = CN, True = EN
        self._bg_color = QColor("#4F46E5")  # Deep Blue
        self._slider_color = QColor("#FFFFFF")
        self._text_color = QColor("#FFFFFF")
        
        # Animation
        # Default is CN (checked=False) -> Slider should be on Right
        self._slider_pos = 38  # Right side (60 - 22)
        self._anim = QPropertyAnimation(self, b"slider_pos", self)
        self._anim.setDuration(200)
        self._anim.setEasingCurve(QEasingCurve.OutQuad)

    def isChecked(self):
        return self._checked

    def setChecked(self, checked):
        if self._checked != checked:
            self._checked = checked
            self.start_animation()
            self.update()
            self.toggled.emit(self._checked)

    def start_animation(self):
        # CN State (checked=False): Slider on Right (width - 22)
        # EN State (checked=True): Slider on Left (2)
        start = self._slider_pos
        end = 2 if self._checked else self.width() - 22
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.start()

    def get_slider_pos(self):
        return self._slider_pos

    def set_slider_pos(self, pos):
        self._slider_pos = pos
        self.update()

    slider_pos = Property(float, get_slider_pos, set_slider_pos)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.setChecked(not self._checked)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        # Draw background
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._bg_color)
        painter.drawRoundedRect(0, 0, self.width(), self.height(), 4, 4)

        # Draw Text
        painter.setPen(self._text_color)
        font = painter.font()
        font.setBold(True)
        font.setPointSize(10)
        painter.setFont(font)
        
        # Text Logic based on user requirement:
        # EN State (White slider on Left): Text "EN" on Right (Background color area)
        # CN State (White slider on Right): Text "CN" on Left (Background color area)
        
        if self._checked:
            # EN State: Slider is on the LEFT (pos ~2)
            # Text "EN" should be on the RIGHT
            text_rect = QRect(24, 0, 36, 24)
            painter.drawText(text_rect, Qt.AlignCenter, "EN")
        else:
            # CN State: Slider is on the RIGHT (pos ~38)
            # Text "CN" should be on the LEFT
            text_rect = QRect(0, 0, 36, 24)
            painter.drawText(text_rect, Qt.AlignCenter, "CN")

        # Draw Slider (White Square)
        # Size 20x20, centered vertically
        slider_rect = QRect(int(self._slider_pos), 2, 20, 20)
        painter.setBrush(self._slider_color)
        painter.drawRoundedRect(slider_rect, 2, 2)
