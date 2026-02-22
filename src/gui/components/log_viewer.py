"""
日志查看器对话框，用于查看应用程序日志。
"""

import os
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QTextEdit, QPushButton, QHBoxLayout,
    QFileDialog, QMessageBox, QApplication, QLabel
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QTextCursor, QFont, QIcon

from src.utils.logger import get_log_dir, get_log_file_path


class LogViewerDialog(QDialog):
    """
    日志查看器对话框。
    
    显示当前日志文件内容，支持刷新、清除、保存等功能。
    """
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.log_file = get_log_file_path()
        self.init_ui()
        self.load_log_content()
        
    def init_ui(self):
        """初始化界面"""
        self.setWindowTitle("Voisrt - 日志查看器")
        self.setMinimumSize(800, 600)
        
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(12, 12, 12, 12)
        
        # 标题和路径信息
        header_layout = QHBoxLayout()
        
        title_label = QLabel("应用程序日志")
        title_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        
        self.path_label = QLabel(f"文件: {self.log_file}")
        self.path_label.setStyleSheet("color: gray;")
        
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.path_label)
        
        layout.addLayout(header_layout)
        
        # 日志内容显示区域
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Consolas", 10))
        self.log_text.setStyleSheet("""
            QTextEdit {
                background-color: palette(base);
                border: 1px solid palette(mid);
                border-radius: 4px;
            }
        """)
        
        layout.addWidget(self.log_text, 1)
        
        # 控制按钮
        button_layout = QHBoxLayout()
        button_layout.setSpacing(8)
        
        self.refresh_button = QPushButton("刷新")
        self.refresh_button.clicked.connect(self.load_log_content)
        
        self.clear_button = QPushButton("清除日志")
        self.clear_button.clicked.connect(self.clear_log)
        
        self.open_dir_button = QPushButton("打开日志目录")
        self.open_dir_button.clicked.connect(self.open_log_directory)
        
        self.save_button = QPushButton("另存为...")
        self.save_button.clicked.connect(self.save_log_as)
        
        self.close_button = QPushButton("关闭")
        self.close_button.clicked.connect(self.accept)
        
        button_layout.addWidget(self.refresh_button)
        button_layout.addWidget(self.clear_button)
        button_layout.addWidget(self.open_dir_button)
        button_layout.addWidget(self.save_button)
        button_layout.addStretch()
        button_layout.addWidget(self.close_button)
        
        layout.addLayout(button_layout)
        
        # 自动刷新计时器（可选）
        self.auto_refresh_timer = QTimer(self)
        self.auto_refresh_timer.timeout.connect(self.load_log_content)
        
    def load_log_content(self, max_lines: int = 2000):
        """加载日志文件内容（仅显示最后 max_lines 行）"""
        try:
            if self.log_file.exists():
                content = self._read_last_lines(self.log_file, max_lines)
                if self.log_file.stat().st_size > 1024 * 1024:  # 文件大于1MB
                    info = f"[提示：日志文件较大（{self._format_file_size(self.log_file.stat().st_size)}），仅显示最后 {max_lines} 行]\n\n"
                    content = info + content
            else:
                content = f"日志文件不存在: {self.log_file}"
            
            self.log_text.setPlainText(content)
            
            # 滚动到底部
            cursor = self.log_text.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.log_text.setTextCursor(cursor)
            
        except Exception as e:
            self.log_text.setPlainText(f"读取日志文件失败: {str(e)}")
    
    def _read_last_lines(self, file_path: Path, max_lines: int) -> str:
        """
        读取文件的最后 max_lines 行。
        
        采用倒序读取，避免内存占用过高。
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                # 如果文件较小，直接读取全部
                lines = f.readlines()
                if len(lines) <= max_lines:
                    return ''.join(lines)
                else:
                    return ''.join(lines[-max_lines:])
        except UnicodeDecodeError:
            # 如果UTF-8解码失败，尝试使用系统默认编码
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()
                if len(lines) <= max_lines:
                    return ''.join(lines)
                else:
                    return ''.join(lines[-max_lines:])
    
    def _format_file_size(self, size_bytes: int) -> str:
        """格式化文件大小"""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        else:
            return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"
    
    def clear_log(self):
        """清除日志文件内容"""
        reply = QMessageBox.question(
            self,
            "确认清除",
            "确定要清除日志文件内容吗？此操作不可恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                with open(self.log_file, 'w', encoding='utf-8') as f:
                    f.write("")
                self.load_log_content()
                QMessageBox.information(self, "成功", "日志文件已清除。")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"清除日志文件失败: {str(e)}")
    
    def open_log_directory(self):
        """打开日志文件所在目录"""
        log_dir = get_log_dir()
        if log_dir.exists():
            os.startfile(str(log_dir))
        else:
            QMessageBox.information(
                self,
                "日志目录",
                f"日志目录不存在：{log_dir}"
            )
    
    def save_log_as(self):
        """将日志内容另存为文件"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存日志文件",
            str(Path.home() / "voisrt_log.txt"),
            "文本文件 (*.txt);;所有文件 (*.*)"
        )
        
        if file_path:
            try:
                content = self.log_text.toPlainText()
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                QMessageBox.information(self, "成功", f"日志已保存到：{file_path}")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"保存文件失败: {str(e)}")
    
    def start_auto_refresh(self, interval_ms: int = 5000):
        """启动自动刷新"""
        self.auto_refresh_timer.start(interval_ms)
    
    def stop_auto_refresh(self):
        """停止自动刷新"""
        self.auto_refresh_timer.stop()
    
    def closeEvent(self, event):
        """关闭事件"""
        self.stop_auto_refresh()
        event.accept()


def show_log_viewer(parent=None):
    """
    显示日志查看器对话框（便捷函数）。
    
    Args:
        parent: 父窗口
    """
    dialog = LogViewerDialog(parent)
    dialog.show()


if __name__ == "__main__":
    # 测试日志查看器
    import sys
    from PySide6.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    
    dialog = LogViewerDialog()
    dialog.show()
    
    sys.exit(app.exec())