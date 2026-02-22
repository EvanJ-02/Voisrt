from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon

class ModernCard(QFrame):
    """现代风格卡片组件"""
    def __init__(self, title="", icon=None, parent=None):
        super().__init__(parent)
        self.setObjectName("modern_card")
        self.setProperty("class", "modern-card")
        self.title_label = None
        self.title_layout = None
        
        # 主布局
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        
        # 标题栏
        if title:
            self.title_bar = QFrame()
            self.title_bar.setProperty("class", "card-header")
            title_layout = QHBoxLayout(self.title_bar)
            title_layout.setContentsMargins(12, 8, 12, 8)
            title_layout.setSpacing(6)
            
            if icon:
                icon_label = QLabel()
                icon_label.setPixmap(icon.pixmap(14, 14))
                title_layout.addWidget(icon_label)
            
            self.title_label = QLabel(title)
            self.title_label.setProperty("class", "card-title")
            title_layout.addWidget(self.title_label)
            title_layout.addStretch()
            
            self.title_layout = title_layout
            self.main_layout.addWidget(self.title_bar)
        
        # 内容区域
        self.content_widget = QWidget()
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(12, 12, 12, 12)
        self.content_layout.setSpacing(10)
        self.main_layout.addWidget(self.content_widget)

    def add_widget(self, widget):
        self.content_layout.addWidget(widget)

    def add_layout(self, layout):
        self.content_layout.addLayout(layout)

    def add_header_widget(self, widget):
        """在标题栏标题后添加控件（左侧，Stretch 之前）"""
        if self.title_layout:
            # Insert before the stretch (last item)
            self.title_layout.insertWidget(self.title_layout.count() - 1, widget)

    def add_header_action(self, widget):
        """在标题栏最右侧添加控件（Stretch 之后）"""
        if self.title_layout:
            self.title_layout.addWidget(widget)

    def set_title(self, title: str):
        """设置卡片标题"""
        if self.title_label:
            self.title_label.setText(title)
