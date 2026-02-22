"""
基于 QPalette 的主题管理器，实现明暗主题切换。
不使用第三方主题库，完全基于 PySide6 原生能力。
"""

from enum import Enum
from typing import Optional, Dict, Any
from PySide6.QtGui import QPalette, QColor
from PySide6.QtCore import Qt


class ThemeMode(str, Enum):
    """主题模式枚举"""
    LIGHT = "light"
    DARK = "dark"
    SYSTEM = "system"  # 跟随系统（未来扩展）


class ThemeManager:
    """
    主题管理器，基于 QPalette 实现明暗主题切换。
    
    使用 Fusion 样式 + 自定义调色板，无需第三方依赖。
    """
    
    # 浅色主题颜色定义
    LIGHT_PALETTE = {
        "window": QColor(240, 240, 240),
        "window_text": QColor(0, 0, 0),
        "base": QColor(255, 255, 255),
        "alternate_base": QColor(245, 245, 245),
        "text": QColor(0, 0, 0),
        "button": QColor(240, 240, 240),
        "button_text": QColor(0, 0, 0),
        "bright_text": QColor(255, 255, 255),
        "highlight": QColor(10, 17, 114),  # #0A1172
        "highlighted_text": QColor(255, 255, 255),
        "link": QColor(10, 17, 114),  # #0A1172
        "link_visited": QColor(10, 17, 114),  # #0A1172
        "tool_tip_base": QColor(255, 255, 220),
        "tool_tip_text": QColor(0, 0, 0),
        "placeholder_text": QColor(160, 160, 160),
    }
    
    # 深色主题颜色定义
    DARK_PALETTE = {
        "window": QColor(53, 53, 53),
        "window_text": QColor(255, 255, 255),
        "base": QColor(35, 35, 35),
        "alternate_base": QColor(45, 45, 45),
        "text": QColor(240, 240, 240),
        "button": QColor(53, 53, 53),
        "button_text": QColor(255, 255, 255),
        "bright_text": QColor(255, 255, 255),
        "highlight": QColor(10, 17, 114),  # #0A1172
        "highlighted_text": QColor(255, 255, 255),
        "link": QColor(64, 156, 255),
        "link_visited": QColor(179, 128, 255),
        "tool_tip_base": QColor(60, 60, 60),
        "tool_tip_text": QColor(255, 255, 255),
        "placeholder_text": QColor(160, 160, 160),
    }
    
    def __init__(self):
        self._current_theme = ThemeMode.LIGHT
        self._palette = QPalette()
        self._apply_theme(self._current_theme)
    
    @property
    def current_theme(self) -> ThemeMode:
        """获取当前主题模式"""
        return self._current_theme
    
    def set_theme(self, theme: ThemeMode) -> None:
        """
        设置主题模式。
        
        Args:
            theme: 主题模式（light/dark/system）
        """
        if theme not in ThemeMode:
            raise ValueError(f"无效的主题模式: {theme}")
        
        self._current_theme = theme
        self._apply_theme(theme)
    
    def _apply_theme(self, theme: ThemeMode) -> None:
        """应用主题到调色板"""
        color_map = self.LIGHT_PALETTE if theme == ThemeMode.LIGHT else self.DARK_PALETTE
        
        # 设置调色板颜色角色
        self._palette.setColor(QPalette.ColorRole.Window, color_map["window"])
        self._palette.setColor(QPalette.ColorRole.WindowText, color_map["window_text"])
        self._palette.setColor(QPalette.ColorRole.Base, color_map["base"])
        self._palette.setColor(QPalette.ColorRole.AlternateBase, color_map["alternate_base"])
        self._palette.setColor(QPalette.ColorRole.Text, color_map["text"])
        self._palette.setColor(QPalette.ColorRole.Button, color_map["button"])
        self._palette.setColor(QPalette.ColorRole.ButtonText, color_map["button_text"])
        self._palette.setColor(QPalette.ColorRole.BrightText, color_map["bright_text"])
        self._palette.setColor(QPalette.ColorRole.Highlight, color_map["highlight"])
        self._palette.setColor(QPalette.ColorRole.HighlightedText, color_map["highlighted_text"])
        self._palette.setColor(QPalette.ColorRole.Link, color_map["link"])
        self._palette.setColor(QPalette.ColorRole.LinkVisited, color_map["link_visited"])
        self._palette.setColor(QPalette.ColorRole.ToolTipBase, color_map["tool_tip_base"])
        self._palette.setColor(QPalette.ColorRole.ToolTipText, color_map["tool_tip_text"])
        self._palette.setColor(QPalette.ColorRole.PlaceholderText, color_map["placeholder_text"])
    
    def get_palette(self) -> QPalette:
        """获取当前主题的调色板"""
        return self._palette
    
    def toggle_theme(self) -> ThemeMode:
        """切换主题（明暗切换）"""
        new_theme = ThemeMode.DARK if self._current_theme == ThemeMode.LIGHT else ThemeMode.LIGHT
        self.set_theme(new_theme)
        return new_theme
    
    def get_theme_colors(self, theme: Optional[ThemeMode] = None) -> Dict[str, str]:
        """
        获取主题颜色字典（用于调试或自定义控件）。
        
        Args:
            theme: 主题模式，如果为 None 则使用当前主题
            
        Returns:
            颜色名称到十六进制字符串的映射
        """
        target_theme = theme or self._current_theme
        color_map = self.LIGHT_PALETTE if target_theme == ThemeMode.LIGHT else self.DARK_PALETTE
        
        return {
            name: color.name()  # 转换为十六进制字符串，如 "#FF0000"
            for name, color in color_map.items()
        }


def apply_theme_to_app(app, theme: ThemeMode = ThemeMode.LIGHT) -> None:
    """
    便捷函数：将主题应用到 QApplication。
    
    Args:
        app: QApplication 实例
        theme: 主题模式
    """
    from PySide6.QtWidgets import QApplication
    
    if not isinstance(app, QApplication):
        raise TypeError("app 必须是 QApplication 实例")
    
    # 设置 Fusion 样式（现代跨平台样式）
    app.setStyle("Fusion")
    
    # 创建主题管理器并应用主题
    theme_manager = ThemeManager()
    theme_manager.set_theme(theme)
    
    # 应用调色板到整个应用
    app.setPalette(theme_manager.get_palette())


if __name__ == "__main__":
    # 测试主题管理器
    from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QPushButton, QLabel
    import sys
    
    app = QApplication(sys.argv)
    
    # 创建测试窗口
    window = QWidget()
    window.setWindowTitle("主题管理器测试")
    layout = QVBoxLayout()
    
    label = QLabel("这是一个测试标签")
    button = QPushButton("切换主题")
    
    layout.addWidget(label)
    layout.addWidget(button)
    window.setLayout(layout)
    
    # 创建主题管理器
    theme_manager = ThemeManager()
    
    def toggle_theme():
        new_theme = theme_manager.toggle_theme()
        app.setPalette(theme_manager.get_palette())
        label.setText(f"当前主题: {new_theme.value}")
    
    button.clicked.connect(toggle_theme)
    
    # 应用初始主题
    apply_theme_to_app(app, ThemeMode.LIGHT)
    label.setText(f"当前主题: {theme_manager.current_theme.value}")
    
    window.show()
    sys.exit(app.exec())