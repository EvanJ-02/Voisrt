from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QPushButton, QFrame
from PySide6.QtCore import Qt, QPoint, Signal
from PySide6.QtGui import QIcon, QColor, QPainter, QBrush, QPixmap

class ModernTitleBar(QFrame):
    """现代风格标题栏"""
    minimizeClicked = Signal()
    closeClicked = Signal()

    def __init__(self, title="Voisrt", parent=None, icon_path: str = ""):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.setObjectName("title_bar")
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 0, 0)
        layout.setSpacing(8)
        
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(20, 20)
        self.icon_label.setObjectName("window_icon")
        if icon_path:
            pm = QPixmap(icon_path)
            if not pm.isNull():
                self.icon_label.setPixmap(pm.scaled(20, 20, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(self.icon_label)

        self.title_label = QLabel(f"{title} - SRT Maker")
        self.title_label.setObjectName("window_title")
        layout.addWidget(self.title_label)
        
        layout.addStretch()
        
        # 窗口控制按钮容器
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(2)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        
        # 最小化按钮
        self.min_btn = QPushButton("—")
        self.min_btn.setObjectName("min_btn")
        self.min_btn.setFixedSize(36, 28)
        self.min_btn.clicked.connect(self.minimizeClicked.emit)
        controls_layout.addWidget(self.min_btn)
        
        # 关闭按钮
        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("close_btn")
        self.close_btn.setFixedSize(36, 28)
        self.close_btn.clicked.connect(self.closeClicked.emit)
        controls_layout.addWidget(self.close_btn)
        
        layout.addLayout(controls_layout)
        
        # 拖拽相关变量
        self._drag_pos = None

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos:
            self.window().move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
