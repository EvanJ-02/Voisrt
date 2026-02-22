"""
文件列表项组件，包含文件名/信息和进度条。
"""

from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel, QProgressBar
from PySide6.QtCore import Qt, QSize


class FileItemWidget(QWidget):
    """
    自定义文件列表项组件。
    
    包含：
    - 文件名/信息标签（左侧）
    - 进度条（右侧）
    """
    
    def __init__(self, file_info: str, parent=None):
        super().__init__(parent)
        self.file_info = file_info
        self.status = "pending"
        self.init_ui()
    
    def init_ui(self):
        """初始化界面"""
        # 设置最小高度，防止在列表中被压缩
        self.setMinimumHeight(45)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(15)
        
        self.label = QLabel(self.file_info)
        self.label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.label.setStyleSheet("QLabel { color: #333333; font-size: 11px; }")
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedWidth(150)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p%")
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #cccccc;
                border-radius: 4px;
                text-align: center;
                background-color: #f0f0f0;
                height: 18px;
            }
            QProgressBar::chunk {
                background-color: #0A1172;
                border-radius: 3px;
            }
        """)
        # 默认显示 0%，以便用户看到布局结构
        self.progress_bar.show()
        
        layout.addWidget(self.label, 1)
        layout.addWidget(self.progress_bar, 0)
    
    def sizeHint(self):
        """返回建议大小"""
        # 显式提供 SizeHint，确保 QListWidget 能正确计算行高
        # 宽度设为 0 表示由父容器决定宽度
        return QSize(0, 45)

    def set_progress(self, value: int):
        """设置进度值"""
        self.progress_bar.setValue(value)
        self.progress_bar.show()
    
    def show_progress(self):
        """显示进度条"""
        self.progress_bar.show()
    
    def hide_progress(self):
        """隐藏进度条"""
        # 不再真的隐藏组件，而是重置为 0，保持布局稳定
        self.progress_bar.setValue(0)
    
    def set_file_info(self, text: str):
        """设置文件信息文本"""
        self.label.setText(text)

    def set_status(self, status: str):
        """设置文件处理状态"""
        self.status = status
