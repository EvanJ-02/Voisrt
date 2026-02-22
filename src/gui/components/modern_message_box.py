from PySide6.QtWidgets import (
    QDialog, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QMessageBox
)
from PySide6.QtCore import Qt, QPoint, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsDropShadowEffect

from src.gui.components.modern_widgets import ModernButton
from src.utils.i18n import tr

class ModernMessageBox(QDialog):
    """
    现代风格消息弹窗，无标题栏，极简设计。
    """
    def __init__(self, title, text, buttons=None, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        self.title_text = title
        self.message_text = text
        self.buttons_config = buttons or [] # List of (text, role, variant)
        self.clicked_button_role = None

        self._drag_pos = None
        
        self.init_ui()

    def init_ui(self):
        # 主容器
        self.container = QFrame(self)
        self.container.setObjectName("message_box_container")
        self.container.setStyleSheet("""
            QFrame#message_box_container {
                background-color: white;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
            }
            QLabel#msg_title {
                color: #FFFFFF;
                font-size: 11px;
                font-weight: bold;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
            }
            QLabel#msg_content {
                color: #334155;
                font-size: 13px;
                line-height: 1.6;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
            }
        """)
        
        # 阴影效果
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 40))
        shadow.setOffset(0, 4)
        self.container.setGraphicsEffect(shadow)
        
        # 布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10) # 给阴影留空间
        main_layout.addWidget(self.container)
        
        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(24, 24, 24, 24)
        container_layout.setSpacing(16)
        
        # 标题
        if self.title_text:
            title_label = QLabel(self.title_text)
            title_label.setObjectName("msg_title")
            title_label.setWordWrap(True)
            container_layout.addWidget(title_label)
            
        # 内容
        content_label = QLabel(self.message_text)
        content_label.setObjectName("msg_content")
        content_label.setWordWrap(True)
        container_layout.addWidget(content_label)
        
        container_layout.addStretch()
        
        # 按钮区域
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        btn_layout.addStretch()
        
        for btn_text, role, variant in self.buttons_config:
            btn = ModernButton(btn_text, variant=variant)
            btn.setMinimumWidth(80)
            btn.setFixedHeight(32)
            # 使用闭包捕获 role
            btn.clicked.connect(lambda checked=False, r=role: self.on_button_clicked(r))
            btn_layout.addWidget(btn)
            
        container_layout.addLayout(btn_layout)
        
        # 设置最小宽度
        self.setMinimumWidth(320)
        self.setMaximumWidth(480)

    def on_button_clicked(self, role):
        self.clicked_button_role = role
        self.accept() if role in [QMessageBox.AcceptRole, QMessageBox.Yes, QMessageBox.Ok] else self.reject()

    # --- 拖拽逻辑 ---
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None

    # --- 静态方法 ---
    @staticmethod
    def information(parent, title, text):
        dlg = ModernMessageBox(title, text, buttons=[(tr("confirm"), QMessageBox.AcceptRole, "primary")], parent=parent)
        dlg.exec()

    @staticmethod
    def warning(parent, title, text):
        dlg = ModernMessageBox(title, text, buttons=[(tr("confirm"), QMessageBox.AcceptRole, "primary")], parent=parent)
        dlg.exec()

    @staticmethod
    def critical(parent, title, text):
        dlg = ModernMessageBox(title, text, buttons=[(tr("confirm"), QMessageBox.AcceptRole, "primary")], parent=parent)
        dlg.exec()

    @staticmethod
    def question(parent, title, text):
        # 返回 QMessageBox.Yes 或 QMessageBox.No
        dlg = ModernMessageBox(
            title, 
            text, 
            buttons=[
                (tr("confirm"), QMessageBox.Yes, "primary"),
                (tr("cancel"), QMessageBox.No, "outline")
            ], 
            parent=parent
        )
        if dlg.exec() == QDialog.Accepted:
            return QMessageBox.Yes
        return QMessageBox.No
