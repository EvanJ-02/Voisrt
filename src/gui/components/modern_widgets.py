from PySide6.QtWidgets import QPushButton, QLineEdit, QCheckBox, QComboBox, QFrame, QLabel, QHBoxLayout, QListView
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QCursor

class ModernButton(QPushButton):
    """现代风格按钮"""
    def __init__(self, text="", icon=None, variant="primary", size="md", parent=None):
        super().__init__(text, parent)
        self.variant = variant
        self.setProperty("variant", variant)
        self.setProperty("size", size)
        if icon:
            self.setIcon(icon)
        self.setCursor(Qt.PointingHandCursor)

class ModernInput(QLineEdit):
    """现代风格输入框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("class", "modern-input")

class ModernCheckbox(QCheckBox):
    """现代风格复选框"""
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)

class ModernSelect(QComboBox):
    """现代风格下拉框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setProperty("class", "modern-select")
        self.setView(QListView()) # 为了更好的样式控制

class Separator(QFrame):
    """分割线"""
    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(parent)
        if orientation == Qt.Horizontal:
            self.setFrameShape(QFrame.HLine)
            self.setFixedHeight(1)
        else:
            self.setFrameShape(QFrame.VLine)
            self.setFixedWidth(1)
        self.setFrameShadow(QFrame.Plain)
        self.setProperty("class", "separator")
