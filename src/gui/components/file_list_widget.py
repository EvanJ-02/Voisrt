"""
文件列表组件，支持拖放、多选、移除等操作。
"""

import os
import subprocess
import sys
import json
from pathlib import Path
from typing import List, Optional, Dict

from PySide6.QtWidgets import (
    QListWidget, QListWidgetItem, QAbstractItemView, QMenu, QApplication
)
from PySide6.QtCore import Qt, Signal, QMimeData, QUrl, QPoint, QThreadPool, QRunnable, QObject, Slot, QSize
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QContextMenuEvent, QKeyEvent, QPainter, QColor

from src.utils.constants import is_video_file
from src.utils.config_manager import get_config
from src.utils.i18n import tr
from src.utils import path_utils
from src.gui.components.file_item_widget import FileItemWidget


def _get_subprocess_flags():
    if sys.platform == "win32":
        return subprocess.CREATE_NO_WINDOW
    return 0


class DurationWorkerSignals(QObject):
    """时长获取工作线程信号"""
    finished = Signal(str, float)  # file_path, duration


class DurationWorker(QRunnable):
    """后台获取视频时长的工作线程"""
    
    def __init__(self, file_path: str, ffprobe_path: str):
        super().__init__()
        self.file_path = file_path
        self.ffprobe_path = ffprobe_path
        self.signals = DurationWorkerSignals()
    
    def run(self):
        """执行时长获取任务"""
        try:
            if not self.ffprobe_path or not os.path.exists(self.ffprobe_path):
                # 如果找不到 ffprobe，直接返回 -1
                self.signals.finished.emit(self.file_path, -1.0)
                return

            # 尝试 JSON 格式
            cmd = [
                self.ffprobe_path,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "format=duration",
                "-of", "json",
                self.file_path
            ]
            # 增加超时时间防止卡死，但在这个后台线程中不会阻塞 UI
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15, encoding='utf-8', errors='ignore', creationflags=_get_subprocess_flags())
            
            if result.returncode == 0:
                try:
                    data = json.loads(result.stdout)
                    format_info = data.get("format", {})
                    duration = float(format_info.get("duration", 0))
                    self.signals.finished.emit(self.file_path, duration)
                    return
                except json.JSONDecodeError:
                    pass
            
            # 回退机制：尝试默认格式
            cmd_fallback = [
                self.ffprobe_path,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                self.file_path
            ]
            result_fallback = subprocess.run(cmd_fallback, capture_output=True, text=True, timeout=15, encoding='utf-8', errors='ignore', creationflags=_get_subprocess_flags())
            
            if result_fallback.returncode == 0:
                try:
                    duration = float(result_fallback.stdout.strip())
                    self.signals.finished.emit(self.file_path, duration)
                    return
                except ValueError:
                    pass
            
            self.signals.finished.emit(self.file_path, -1.0)
                
        except Exception:
            self.signals.finished.emit(self.file_path, -1.0)


class FileListWidget(QListWidget):
    """
    支持拖放的文件列表组件。
    
    功能：
    - 拖放添加文件
    - 右键菜单（移除、清空）
    - 键盘快捷键（Delete 移除所选）
    - 文件去重
    """
    
    # 自定义信号
    files_added = Signal(list)  # 文件添加信号
    files_removed = Signal(list)  # 文件移除信号
    
    def __init__(self, parent=None, ffprobe_path: Optional[str] = None):
        super().__init__(parent)
        self.ffprobe_path = self._resolve_ffprobe_path(ffprobe_path)
        self._item_widgets: Dict[str, FileItemWidget] = {}
        self._thread_pool = QThreadPool()  # 线程池用于异步获取时长
        self.init_ui()
        self.setup_connections()

    def _resolve_ffprobe_path(self, ffprobe_path: Optional[str]) -> Optional[str]:
        if ffprobe_path and os.path.exists(ffprobe_path):
            return ffprobe_path

        try:
            cfg = get_config()
            if cfg.ffprobe_path and os.path.exists(cfg.ffprobe_path):
                return cfg.ffprobe_path
        except Exception:
            pass

        try:
            candidate = path_utils.get_ffprobe_path()
            if candidate and candidate.exists():
                return str(candidate)
        except Exception:
            pass

        return None
    
    def init_ui(self):
        """初始化界面"""
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setMinimumHeight(200)
        self.setAcceptDrops(True)
        
        # 设置占位符文本
        # 占位文本已移除，因为 QListWidget 不支持 setPlaceholderText
        
        # 设置样式
        # 样式由外部 QSS 控制
        self.setProperty("class", "file-list")
    
    def setup_connections(self):
        """设置信号连接"""
        # 项目选择变化时更新状态
        self.itemSelectionChanged.connect(self._on_selection_changed)
    
    def set_ffprobe_path(self, ffprobe_path: str):
        """设置 FFprobe 路径"""
        self.ffprobe_path = ffprobe_path
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        """拖拽进入事件"""
        if event.mimeData().hasUrls():
            # 检查是否有有效的视频文件
            urls = event.mimeData().urls()
            for url in urls:
                if url.isLocalFile():
                    file_path = url.toLocalFile()
                    if self._is_video_file(file_path):
                        event.acceptProposedAction()
                        return
            
        event.ignore()
    
    def dragMoveEvent(self, event):
        """拖拽移动事件"""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()
    
    def dropEvent(self, event: QDropEvent):
        """拖拽释放事件"""
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            file_paths = []
            
            for url in urls:
                if url.isLocalFile():
                    file_path = url.toLocalFile()
                    if self._is_video_file(file_path):
                        file_paths.append(file_path)
            
            if file_paths:
                self.add_files(file_paths)
                event.acceptProposedAction()
                return
        
        event.ignore()
    
    def contextMenuEvent(self, event: QContextMenuEvent):
        """右键菜单事件"""
        menu = QMenu(self)
        
        # 根据选择状态动态添加菜单项
        has_selection = len(self.selectedItems()) > 0
        has_items = self.count() > 0
        
        if has_selection:
            remove_action = menu.addAction(tr("remove_selected"))
            remove_action.triggered.connect(self.remove_selected)
        
        if has_items:
            clear_action = menu.addAction(tr("clear_list"))
            clear_action.triggered.connect(self.clear_all)
        
        if has_selection or has_items:
            menu.addSeparator()
        
        open_folder_action = menu.addAction(tr("open_in_explorer"))
        open_folder_action.triggered.connect(self.open_selected_in_explorer)
        
        if menu.actions():
            menu.exec(event.globalPos())
    
    def paintEvent(self, event):
        """绘制事件，用于显示空状态占位符"""
        super().paintEvent(event)
        
        if self.count() == 0:
            painter = QPainter(self.viewport())
            painter.save()
            
            # 设置抗锯齿
            painter.setRenderHint(QPainter.Antialiasing)
            
            # 设置字体颜色 #64748b (slate-500)
            painter.setPen(QColor("#64748b"))
            
            # 设置字体大小 11px
            font = self.font()
            font.setPixelSize(11)
            painter.setFont(font)
            
            # 绘制居中文本
            text = tr("empty_list_placeholder")
            painter.drawText(self.rect(), Qt.AlignCenter, text)
            
            painter.restore()

    def keyPressEvent(self, event: QKeyEvent):
        """键盘事件"""
        if event.key() == Qt.Key.Key_Delete:
            self.remove_selected()
            event.accept()
        elif event.key() == Qt.Key.Key_A and event.modifiers() == Qt.KeyboardModifier.ControlModifier:
            self.selectAll()
            event.accept()
        else:
            super().keyPressEvent(event)
    
    def add_files(self, file_paths: List[str]) -> List[str]:
        """
        添加文件到列表。
        
        Args:
            file_paths: 文件路径列表
            
        Returns:
            实际添加的文件路径列表（已去重）
        """
        added_files = []
        
        for file_path in file_paths:
            if not os.path.isfile(file_path):
                continue
            
            # 检查是否已存在
            if self._file_exists(file_path):
                continue
            
            # 创建列表项和自定义组件
            item = QListWidgetItem()
            self.addItem(item)
            
            # 初始显示"获取中..."
            file_name = os.path.basename(file_path)
            file_size = self._format_file_size(file_path)
            initial_info = f"{file_name} ({file_size}, time...)"
            
            widget = FileItemWidget(initial_info)
            widget.set_status("pending")
            self._item_widgets[file_path] = widget
            item.setData(Qt.ItemDataRole.UserRole, file_path)
            item.setToolTip(file_path)
            
            # 关键：设置 item 的大小提示，确保 widget 能完整显示
            # 使用 0 宽度让 QListWidget 自动管理宽度，固定高度确保显示内容
            item.setSizeHint(QSize(0, 50))
            
            self.setItemWidget(item, widget)
            added_files.append(file_path)
            
            # 异步获取时长
            if self.ffprobe_path:
                worker = DurationWorker(file_path, self.ffprobe_path)
                worker.signals.finished.connect(self._on_duration_fetched)
                self._thread_pool.start(worker)
            else:
                # 如果没有 ffprobe，显示未知
                self._update_item_info(file_path, "未知时长")
            
            QApplication.processEvents()
        
        if added_files:
            self.files_added.emit(added_files)
            self._update_status()
        
        return added_files
    
    def _on_duration_fetched(self, file_path: str, duration: float):
        """处理异步获取到的时长"""
        duration_str = self._format_duration(duration) if duration >= 0 else "未知时长"
        self._update_item_info(file_path, duration_str)
        
    def _update_item_info(self, file_path: str, duration_str: str):
        """更新列表项的文件信息"""
        if file_path in self._item_widgets:
            widget = self._item_widgets[file_path]
            file_name = os.path.basename(file_path)
            file_size = self._format_file_size(file_path)
            new_info = f"{file_name} ({file_size}, {duration_str})"
            widget.set_file_info(new_info)

    def _create_file_info(self, file_path: str) -> str:
        """创建文件信息文本（仅用于同步调用，现主要用于测试或回退）"""
        file_name = os.path.basename(file_path)
        file_size = self._format_file_size(file_path)
        # 注意：此方法不再自动获取时长，避免阻塞
        return f"{file_name} ({file_size})"
    
    def remove_selected(self):
        """移除所选文件"""
        selected_items = self.selectedItems()
        if not selected_items:
            return
        
        removed_files = []
        for item in selected_items:
            file_path = item.data(Qt.ItemDataRole.UserRole)
            removed_files.append(file_path)
            if file_path in self._item_widgets:
                del self._item_widgets[file_path]
            self.takeItem(self.row(item))
        
        if removed_files:
            self.files_removed.emit(removed_files)
            self._update_status()
    
    def clear_all(self):
        """清空所有文件"""
        if self.count() == 0:
            return
        
        all_files = list(self._item_widgets.keys())
        
        self._item_widgets.clear()
        self.clear()
        
        self.files_removed.emit(all_files)
        self._update_status()
    
    def get_files(self) -> List[str]:
        """获取所有文件路径"""
        files = []
        for i in range(self.count()):
            item = self.item(i)
            file_path = item.data(Qt.ItemDataRole.UserRole)
            files.append(file_path)
        return files

    def get_pending_files(self) -> List[str]:
        """获取待处理文件路径（按列表展示顺序）"""
        pending_files = []
        for i in range(self.count()):
            item = self.item(i)
            file_path = item.data(Qt.ItemDataRole.UserRole)
            if file_path in self._item_widgets:
                widget = self._item_widgets[file_path]
                if widget.status == "pending":
                    pending_files.append(file_path)
        return pending_files

    def mark_file_status(self, file_key: str, status: str):
        """
        根据文件标识更新对应 item 的状态。

        Args:
            file_key: 文件路径或文件名（basename）
            status: 新状态（pending/processing/completed/error）
        """
        # 优先精确路径匹配
        if file_key in self._item_widgets:
            widget = self._item_widgets[file_key]
            widget.set_status(status)
            return

        # fallback 到 basename 匹配（保持向后兼容）
        basename = os.path.basename(file_key)
        for file_path, widget in self._item_widgets.items():
            if os.path.basename(file_path) == basename:
                widget.set_status(status)
                return
    
    def get_selected_files(self) -> List[str]:
        """获取所选文件路径"""
        files = []
        for item in self.selectedItems():
            file_path = item.data(Qt.ItemDataRole.UserRole)
            files.append(file_path)
        return files
    
    def open_selected_in_explorer(self):
        """在资源管理器中打开所选文件"""
        selected_files = self.get_selected_files()
        if not selected_files:
            return
        
        for file_path in selected_files:
            if os.path.exists(file_path):
                # 在 Windows 中打开文件所在目录并选中文件
                os.startfile(os.path.dirname(file_path))
    
    def _get_video_duration(self, file_path: str) -> str:
        """获取视频时长"""
        if not self.ffprobe_path:
            return "未知时长"
        
        try:
            cmd = [
                self.ffprobe_path,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "format=duration",
                "-of", "json",
                file_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10, creationflags=_get_subprocess_flags())
            
            if result.returncode == 0:
                data = json.loads(result.stdout)
                format_info = data.get("format", {})
                duration = float(format_info.get("duration", 0))
                
                if duration > 0:
                    return self._format_duration(duration)
        except Exception:
            pass
        
        return "未知时长"
    
    def _format_duration(self, seconds: float) -> str:
        """格式化时长为 HH:MM:SS"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes:02d}:{secs:02d}"
    
    def _file_exists(self, file_path: str) -> bool:
        """检查文件是否已存在列表中"""
        for i in range(self.count()):
            item = self.item(i)
            existing_path = item.data(Qt.ItemDataRole.UserRole)
            if existing_path == file_path:
                return True
        return False
    
    def _is_video_file(self, file_path: str) -> bool:
        """检查是否为视频文件"""
        return is_video_file(file_path)
    
    def _format_file_size(self, file_path: str) -> str:
        """格式化文件大小"""
        try:
            size = os.path.getsize(file_path)
            if size < 1024:
                return f"{size} B"
            elif size < 1024 * 1024:
                return f"{size / 1024:.1f} KB"
            elif size < 1024 * 1024 * 1024:
                return f"{size / (1024 * 1024):.1f} MB"
            else:
                return f"{size / (1024 * 1024 * 1024):.1f} GB"
        except OSError:
            return "未知大小"
    
    def _on_selection_changed(self):
        """选择变化事件"""
        # 可以发射信号，但这里先空实现
        pass
    
    def _update_status(self):
        """更新状态（可由外部连接）"""
        # 可以发射状态变化信号
        pass
    
    def set_file_progress(self, file_name: str, progress: int):
        """设置指定文件的进度条"""
        for file_path, widget in self._item_widgets.items():
            if os.path.basename(file_path) == file_name:
                widget.set_progress(progress)
                break
    
    def show_file_progress(self, file_name: str):
        """显示指定文件的进度条"""
        for file_path, widget in self._item_widgets.items():
            if os.path.basename(file_path) == file_name:
                widget.show_progress()
                break
    
    def hide_file_progress(self, file_name: str):
        """隐藏指定文件的进度条"""
        for file_path, widget in self._item_widgets.items():
            if os.path.basename(file_path) == file_name:
                widget.hide_progress()
                break
    
    def hide_all_progress(self):
        """隐藏所有文件的进度条"""
        for widget in self._item_widgets.values():
            widget.hide_progress()


if __name__ == "__main__":
    # 测试组件
    import sys
    from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget, QPushButton, QLabel
    
    app = QApplication(sys.argv)
    
    window = QWidget()
    window.setWindowTitle("文件列表组件测试")
    layout = QVBoxLayout()
    
    label = QLabel("测试文件列表组件（支持拖放）:")
    layout.addWidget(label)
    
    file_list = FileListWidget()
    layout.addWidget(file_list)
    
    # 测试按钮
    test_button = QPushButton("添加测试文件")
    def add_test_files():
        # 添加一些虚拟文件路径（实际使用时需要真实文件）
        test_files = [
            "C:\\test\\video1.mp4",
            "C:\\test\\video2.avi"
        ]
        added = file_list.add_files(test_files)
        print(f"添加了 {len(added)} 个文件")
    
    test_button.clicked.connect(add_test_files)
    layout.addWidget(test_button)
    
    # 状态标签
    status_label = QLabel("文件数: 0")
    layout.addWidget(status_label)
    
    def update_status():
        status_label.setText(f"文件数: {file_list.count()}")
    
    file_list.files_added.connect(lambda files: update_status())
    file_list.files_removed.connect(lambda files: update_status())
    
    window.setLayout(layout)
    window.resize(600, 400)
    window.show()
    
    sys.exit(app.exec())
