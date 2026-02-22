import sys
import os
from pathlib import Path
from typing import Optional, List

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QFileDialog, QMessageBox, QCheckBox, QComboBox, QLineEdit,
    QFrame, QSizePolicy, QGraphicsDropShadowEffect
)
from PySide6.QtCore import Qt, Signal, QSize, QTimer
from PySide6.QtGui import QIcon, QColor

from src.gui.components.modern_title_bar import ModernTitleBar
from src.gui.components.modern_card import ModernCard
from src.gui.components.modern_widgets import ModernButton, ModernInput, ModernCheckbox, ModernSelect, Separator
from src.gui.components.language_toggle import LanguageToggle
from src.gui.components.file_list_widget import FileListWidget
from src.gui.components.modern_message_box import ModernMessageBox
from src.gui.workers import ProcessingWorker
from src.utils.logger import get_logger
from src.utils.config_manager import get_config
from src.utils.i18n import get_ui_language, set_ui_language, tr
from src.utils import path_utils
from src.utils.constants import (
    WHISPER_MODELS,
    LANGUAGE_OPTIONS,
    LANGUAGE_OPTIONS_UI,
    COMPUTE_PRECISION_OPTIONS
)

class ModernMainWindow(QMainWindow):
    """
    现代风格 Voisrt 主窗口，复刻 React 前端设计。
    """
    
    # 自定义信号
    file_added = Signal(list)
    file_removed = Signal(list)
    process_started = Signal()
    process_stopped = Signal()
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.logger = get_logger("voisrt.gui.modern_main_window")
        self.config = get_config()
        self.worker = None
        self._model_label_widget = None
        self._precision_label_widget = None

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.init_ui()
        self.setup_connections()
        self.load_settings()

    def _get_translated_models(self) -> List[str]:
        return [tr("model_turbo"), tr("model_base")]

    def _get_translated_precision(self) -> List[str]:
        return [tr("precision_recommended"), tr("precision_performance"), tr("precision_high")]

    def _populate_model_combo(self, selected_model: Optional[str] = None) -> None:
        if not hasattr(self, "model_combo") or self.model_combo is None:
            return
        self.model_combo.clear()
        self.model_combo.addItem(tr("model_turbo"), "medium")
        self.model_combo.addItem(tr("model_base"), "base")
        if selected_model:
            idx = self.model_combo.findData(selected_model)
            if idx >= 0:
                self.model_combo.setCurrentIndex(idx)

    def _populate_precision_combo(self, selected_precision: Optional[str] = None) -> None:
        if not hasattr(self, "precision_combo") or self.precision_combo is None:
            return
        self.precision_combo.clear()
        self.precision_combo.addItem(tr("precision_recommended"), "int8_float16")
        self.precision_combo.addItem(tr("precision_performance"), "int8")
        self.precision_combo.addItem(tr("precision_high"), "float16")
        if selected_precision:
            idx = self.precision_combo.findData(selected_precision)
            if idx >= 0:
                self.precision_combo.setCurrentIndex(idx)

    def _populate_source_language_combo(self, selected_language: Optional[str] = None) -> None:
        if not hasattr(self, "source_language_combo") or self.source_language_combo is None:
            return

        label_map = {
            "auto": "Auto Language",
            "zh": "Chinese",
            "en": "English",
            "ja": "Japanese",
            "ko": "Korean",
            "fr": "French",
            "de": "German",
            "es": "Spanish",
            "ru": "Russian",
            "pt": "Portuguese",
            "it": "Italian",
        }

        self.source_language_combo.clear()
        for code in LANGUAGE_OPTIONS:
            self.source_language_combo.addItem(label_map.get(code, code), code)

        code = selected_language or "auto"
        idx = self.source_language_combo.findData(code)
        if idx >= 0:
            self.source_language_combo.setCurrentIndex(idx)
        
    def init_ui(self):
        """初始化用户界面"""
        self.setWindowTitle("Voisrt - SRT Maker")
        self.setFixedSize(680, 590) # 固定尺寸，与 React 设计一致

        icon_path = ""
        for p in [
            path_utils.get_resource_root() / "icon-square.png",
            path_utils.get_resource_root() / "icon-square.ico",
            path_utils.get_app_root() / "icon-square.png",
            path_utils.get_app_root() / "icon-square.ico",
            path_utils.get_app_root() / "_internal" / "icon-square.png",
            path_utils.get_app_root() / "_internal" / "icon-square.ico",
        ]:
            if p.exists():
                icon_path = str(p)
                break
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        
        # 主容器（负责圆角和阴影）
        self.container = QFrame()
        self.container.setObjectName("main_container")
        self.container.setProperty("class", "main-window")
        
        # 设置窗口阴影
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 50))
        shadow.setOffset(0, 4)
        self.container.setGraphicsEffect(shadow)
        
        # 创建中心部件
        central_widget = QWidget()
        central_widget.setAttribute(Qt.WA_TranslucentBackground)
        self.setCentralWidget(central_widget)
        
        # 将容器设置为主窗口的中心部件
        # 注意：由于阴影需要空间，我们需要给主窗口留出边距
        layout_container = QVBoxLayout(central_widget)
        layout_container.setContentsMargins(10, 10, 10, 10)
        layout_container.addWidget(self.container)
        
        # 容器内部布局
        self.main_layout = QVBoxLayout(self.container)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        
        # 1. 标题栏
        self.title_bar = ModernTitleBar("Voisrt", self, icon_path=icon_path)
        self.title_bar.minimizeClicked.connect(self.showMinimized)
        self.title_bar.closeClicked.connect(self.close)
        self.main_layout.addWidget(self.title_bar)
        
        # 2. 内容区域
        self.content_widget = QWidget()
        self.content_widget.setObjectName("content_area")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(16, 16, 16, 16)
        self.content_layout.setSpacing(12)
        
        # 文件列表卡片
        self.create_file_list_card()
        
        # 高级设置卡片
        self.create_settings_card()
        
        self.content_layout.addStretch()
        self.main_layout.addWidget(self.content_widget)
        
        # 3. 状态栏
        self.status_bar = QFrame()
        self.status_bar.setFixedHeight(28)
        self.status_bar.setObjectName("status_bar")
        status_layout = QHBoxLayout(self.status_bar)
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setAlignment(Qt.AlignCenter)
        
        self.status_label = QLabel("就绪")
        self.status_label.setObjectName("status_label")
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()
        
        self.version_label = QLabel("Voisrt Version 2.4.4 • Created by @EvanJ-02")
        self.version_label.setObjectName("version_label")
        status_layout.addWidget(self.version_label)
        
        self.main_layout.addWidget(self.status_bar)
        
        # 初始化时立即翻译一次，确保所有硬编码文本被替换
        self.retranslate_ui()

    def create_file_list_card(self):
        """创建文件列表卡片"""
        self.file_card = ModernCard(tr("file_list_title"))
        
        # 1. 拖拽区域/文件列表 (复用 FileListWidget，但需要调整样式)
        self.file_list = FileListWidget()
        self.file_list.setMinimumHeight(100)
        self.file_list.setMaximumHeight(150)
        self.file_card.add_widget(self.file_list)
        
        # 2. 按钮组
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)
        
        self.add_button = ModernButton(tr("open_files"), variant="outline", size="sm")
        self.remove_button = ModernButton(tr("remove_selected"), variant="outline", size="sm")
        self.clear_button = ModernButton(tr("clear_button"), variant="outline", size="sm")
        
        self.remove_button.setEnabled(False)
        self.clear_button.setEnabled(False)
        
        btn_layout.addWidget(self.add_button)
        btn_layout.addWidget(self.remove_button)
        btn_layout.addWidget(self.clear_button)
        self.file_card.add_layout(btn_layout)
        
        # 3. 输出目录
        dir_layout = QHBoxLayout()
        dir_layout.setSpacing(8)
        
        self.dir_label = QLabel(tr("output_dir_label"))
        self.dir_label.setFixedWidth(50)
        
        self.output_dir_edit = ModernInput()
        self.output_dir_edit.setPlaceholderText(tr("output_dir_placeholder"))
        self.output_dir_edit.setReadOnly(True)
        
        self.browse_button = ModernButton("...", variant="outline", size="sm")
        self.browse_button.setFixedWidth(30)
        # self.browse_button.setIcon(QIcon.fromTheme("folder-open")) # 临时移除图标以防跨平台问题
        
        dir_layout.addWidget(self.dir_label)
        dir_layout.addWidget(self.output_dir_edit)
        dir_layout.addWidget(self.browse_button)
        self.file_card.add_layout(dir_layout)
        
        # 4. 复选框
        check_layout = QHBoxLayout()
        check_layout.setSpacing(16)

        self.source_language_combo = ModernSelect()
        self.source_language_combo.setFixedWidth(150)
        self._populate_source_language_combo("auto")

        self.original_subtitle_check = ModernCheckbox("输出原语种字幕")
        self.txt_export_check = ModernCheckbox("同步输出TXT")

        check_layout.addWidget(self.source_language_combo)
        check_layout.addWidget(self.original_subtitle_check)
        check_layout.addWidget(self.txt_export_check)
        check_layout.addStretch()
        self.file_card.add_layout(check_layout)
        
        # 5. 底部大按钮
        action_layout = QHBoxLayout()
        action_layout.setSpacing(8)
        
        self.start_button = ModernButton("开始生成", variant="primary")
        self.start_button.setFixedHeight(32)
        
        self.open_dir_button = ModernButton(tr("open_output_dir"), variant="outline")
        self.open_dir_button.setFixedWidth(80)
        self.open_dir_button.setFixedHeight(32)
        
        action_layout.addWidget(self.start_button)
        action_layout.addWidget(self.open_dir_button)
        self.file_card.add_layout(action_layout)

        # 语言切换按钮
        self.lang_btn = LanguageToggle()
        self.lang_btn.toggled.connect(self.on_toggle_language)
        
        # 初始化按钮状态
        current_lang = get_ui_language()
        self.lang_btn.blockSignals(True)
        self.lang_btn.setChecked(current_lang == "en")
        self.lang_btn.blockSignals(False)
        
        # 使用 add_header_action 添加到最右侧
        self.file_card.add_header_action(self.lang_btn)
        
        self.content_layout.addWidget(self.file_card)

    def create_settings_card(self):
        """创建高级设置卡片"""
        self.settings_card = ModernCard(tr("advanced_settings_title"))
        
        # 1. 自动/手动设置切换
        mode_layout = QHBoxLayout()
        mode_layout.setSpacing(24)
        
        self.auto_optimization_check = ModernCheckbox(tr("auto_optimization"))
        self.manual_settings_check = ModernCheckbox(tr("manual_settings"))

        self.auto_optimization_check.setChecked(True)
        self.manual_settings_check.setChecked(False)

        mode_layout.addWidget(self.auto_optimization_check)
        mode_layout.addWidget(self.manual_settings_check)
        mode_layout.addStretch()
        self.settings_card.add_layout(mode_layout)

        # 2. 分割线
        self.settings_card.add_widget(Separator())

        # 3. 模型和精度选择
        grid_layout = QHBoxLayout()
        grid_layout.setSpacing(12)

        # 模型
        model_layout = QVBoxLayout()
        model_layout.setSpacing(4)
        self._model_label_widget = QLabel(tr("model_label"))
        self.model_combo = ModernSelect()
        self._populate_model_combo()
        model_layout.addWidget(self._model_label_widget)
        model_layout.addWidget(self.model_combo)

        # 精度
        precision_layout = QVBoxLayout()
        precision_layout.setSpacing(4)
        self._precision_label_widget = QLabel(tr("precision_label"))
        self.precision_combo = ModernSelect()
        self._populate_precision_combo()
        precision_layout.addWidget(self._precision_label_widget)
        precision_layout.addWidget(self.precision_combo)

        grid_layout.addLayout(model_layout)
        grid_layout.addLayout(precision_layout)
        self.settings_card.add_layout(grid_layout)

        self.content_layout.addWidget(self.settings_card)

    def setup_connections(self):
        """设置信号连接"""
        # 文件操作
        self.add_button.clicked.connect(self.on_add_files)
        self.remove_button.clicked.connect(self.on_remove_selected)
        self.clear_button.clicked.connect(self.on_clear_all)
        
        self.file_list.itemSelectionChanged.connect(self.on_selection_changed)
        self.file_list.files_added.connect(self.on_files_added)
        self.file_list.files_removed.connect(self.on_files_removed)
        
        # 输出目录
        self.browse_button.clicked.connect(self.on_browse_output_dir)
        self.open_dir_button.clicked.connect(self.on_open_output_dir)
        
        # 开始生成
        self.start_button.clicked.connect(self.on_start_processing)
        
        # 设置联动
        self.auto_optimization_check.toggled.connect(self.on_auto_mode_changed)
        self.manual_settings_check.toggled.connect(self.on_manual_mode_changed)
        
        # 配置保存
        self.model_combo.currentIndexChanged.connect(self.save_settings)
        self.precision_combo.currentIndexChanged.connect(self.save_settings)
        self.source_language_combo.currentIndexChanged.connect(self.save_settings)
        self.original_subtitle_check.stateChanged.connect(self.save_settings)
        self.txt_export_check.stateChanged.connect(self.save_settings)

    # ---------- 逻辑实现 ----------
    
    def on_auto_mode_changed(self, checked):
        self.manual_settings_check.blockSignals(True)
        self.manual_settings_check.setChecked(not checked)
        self.manual_settings_check.blockSignals(False)
        self.update_settings_state()
        self.save_settings()

    def on_manual_mode_changed(self, checked):
        self.auto_optimization_check.blockSignals(True)
        self.auto_optimization_check.setChecked(not checked)
        self.auto_optimization_check.blockSignals(False)
        self.update_settings_state()
        self.save_settings()

    def update_settings_state(self):
        is_manual = self.manual_settings_check.isChecked()
        self.model_combo.setEnabled(is_manual)
        self.precision_combo.setEnabled(is_manual)

    def on_add_files(self):
        file_dialog = QFileDialog(self)
        file_dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
        file_dialog.setNameFilter("视频文件 (*.mp4 *.avi *.mov *.mkv *.flv *.wmv)")
        if file_dialog.exec():
            self.file_list.add_files(file_dialog.selectedFiles())

    def on_remove_selected(self):
        self.file_list.remove_selected()

    def on_clear_all(self):
        if self.file_list.count() > 0:
            if ModernMessageBox.question(self, tr("hint"), tr("confirm_clear")) == QMessageBox.Yes:
                if hasattr(self, 'worker') and self.worker is not None and self.worker.isRunning():
                    self.worker.cancel_processing()
                self.file_list.clear_all()

    def on_selection_changed(self):
        has_selection = len(self.file_list.selectedItems()) > 0
        self.remove_button.setEnabled(has_selection)

    def on_files_added(self, files):
        self.clear_button.setEnabled(self.file_list.count() > 0)
        self.file_added.emit(files)

    def on_files_removed(self, files):
        self.clear_button.setEnabled(self.file_list.count() > 0)
        self.file_removed.emit(files)

    def on_toggle_language(self, checked):
        """切换语言"""
        new_lang = "en" if checked else "zh"
        set_ui_language(new_lang)
        self.retranslate_ui()

    def retranslate_ui(self):
        """更新所有静态文案"""
        self.setWindowTitle(tr("window_title"))
        self.file_card.set_title(tr("file_list_title"))
        # Check if settings_card exists before setting title (it might not be created yet during init_ui -> retranslate_ui call)
        if hasattr(self, 'settings_card'):
            self.settings_card.set_title(tr("advanced_settings_title"))

        self.add_button.setText(tr("open_files"))
        self.remove_button.setText(tr("remove_selected"))
        self.clear_button.setText(tr("clear_button"))
        self.dir_label.setText(tr("output_dir_label"))
        self.browse_button.setText("...")
        self.original_subtitle_check.setText(tr("original_subtitle"))
        self.txt_export_check.setText(tr("export_txt"))
        self.start_button.setText(tr("start_button"))
        self.open_dir_button.setText(tr("open_output_dir"))
        self.output_dir_edit.setPlaceholderText(tr("output_dir_placeholder"))

        if hasattr(self, 'auto_optimization_check'):
            self.auto_optimization_check.setText(tr("auto_optimization"))
        if hasattr(self, 'manual_settings_check'):
            self.manual_settings_check.setText(tr("manual_settings"))

        if self._model_label_widget:
            self._model_label_widget.setText(tr("model_label"))
        if self._precision_label_widget:
            self._precision_label_widget.setText(tr("precision_label"))

        if hasattr(self, 'model_combo'):
            selected_model = self.model_combo.currentData()
            self.model_combo.blockSignals(True)
            self._populate_model_combo(selected_model)
            self.model_combo.blockSignals(False)
        if hasattr(self, 'precision_combo'):
            selected_precision = self.precision_combo.currentData()
            self.precision_combo.blockSignals(True)
            self._populate_precision_combo(selected_precision)
            self.precision_combo.blockSignals(False)

        if hasattr(self, 'source_language_combo'):
            selected_language = self.source_language_combo.currentData()
            self.source_language_combo.blockSignals(True)
            self._populate_source_language_combo(selected_language)
            self.source_language_combo.blockSignals(False)

        self.status_label.setText(tr("status_ready"))

    def on_browse_output_dir(self):
        dir_path = QFileDialog.getExistingDirectory(self, "选择输出目录", self.output_dir_edit.text() or "")
        if dir_path:
            self.output_dir_edit.setText(dir_path)
            self.save_settings()

    def on_open_output_dir(self):
        path = self.output_dir_edit.text() or os.getcwd()
        if os.path.exists(path):
            os.startfile(path)

    def load_settings(self):
        self.auto_optimization_check.blockSignals(True)
        self.manual_settings_check.blockSignals(True)
        self.model_combo.blockSignals(True)
        self.precision_combo.blockSignals(True)
        self.source_language_combo.blockSignals(True)
        self.original_subtitle_check.blockSignals(True)
        self.txt_export_check.blockSignals(True)
        if self.config.output_path:
            self.output_dir_edit.setText(self.config.output_path)
        self.auto_optimization_check.setChecked(self.config.auto_optimization)
        self.manual_settings_check.setChecked(not self.config.auto_optimization)

        self._populate_model_combo()
        model_idx = self.model_combo.findData(self.config.model_selection)
        if model_idx >= 0:
            self.model_combo.setCurrentIndex(model_idx)

        self._populate_precision_combo()
        precision_idx = self.precision_combo.findData(self.config.compute_precision)
        if precision_idx >= 0:
            self.precision_combo.setCurrentIndex(precision_idx)

        self._populate_source_language_combo("auto")

        self.original_subtitle_check.setChecked(self.config.output_original)
        self.txt_export_check.setChecked(self.config.export_txt)
        self.update_settings_state()
        self.auto_optimization_check.blockSignals(False)
        self.manual_settings_check.blockSignals(False)
        self.model_combo.blockSignals(False)
        self.precision_combo.blockSignals(False)
        self.source_language_combo.blockSignals(False)
        self.original_subtitle_check.blockSignals(False)
        self.txt_export_check.blockSignals(False)

    def save_settings(self):
        # 保存设置逻辑
        self.config.auto_optimization = self.auto_optimization_check.isChecked()
        self.config.output_original = self.original_subtitle_check.isChecked()
        self.config.export_txt = self.txt_export_check.isChecked()
        language = self.source_language_combo.currentData()
        if language:
            self.config.language = language
            language_label = self.source_language_combo.currentText()
            print(f"[语言设置] 手动选择语种: {language_label} ({language})")
        model_selection = self.model_combo.currentData()
        if model_selection:
            self.config.model_selection = model_selection
        compute_precision = self.precision_combo.currentData()
        if compute_precision:
            self.config.compute_precision = compute_precision
        output_path = self.output_dir_edit.text().strip()
        if output_path and os.path.isdir(output_path):
            self.config.output_path = output_path
        self.config.save()

    def on_start_processing(self):
        pending_files = self.file_list.get_pending_files()
        
        if len(pending_files) == 0:
            ModernMessageBox.warning(self, tr("hint"), tr("no_files"))
            return
            
        # 锁定界面
        self.start_button.setEnabled(False)
        self.start_button.setText(tr("processing"))
        self.status_label.setText(tr("initializing"))
        
        # 启动 Worker (只提交 pending 文件)
        video_files = [Path(p) for p in pending_files]
        
        # 获取模型和精度
        from src.core.models import ProcessingSettings, ModelType, ComputePrecision

        model_key = self.model_combo.currentData()
        precision_key = self.precision_combo.currentData()

        model_type = ModelType.BASE if model_key == "base" else ModelType.MEDIUM
        precision_map = {
            "int8": ComputePrecision.INT8,
            "int8_float16": ComputePrecision.INT8_FLOAT16,
            "float16": ComputePrecision.FLOAT16,
        }
        compute_precision = precision_map.get(precision_key, ComputePrecision.INT8_FLOAT16)

        settings = ProcessingSettings(
            model_type=model_type,
            compute_precision=compute_precision,
            language=self.source_language_combo.currentData() or "auto",
            output_dir=Path(self.output_dir_edit.text()) if self.output_dir_edit.text() else None,
            output_original_subtitle=self.original_subtitle_check.isChecked(),
            export_txt=self.txt_export_check.isChecked()
        )
        
        self.worker = ProcessingWorker()
        self.worker.set_task_data(video_files, settings)
        self.worker.file_started.connect(self.on_file_started)
        self.worker.progress_updated.connect(self.on_progress_updated)
        self.worker.file_completed.connect(self.on_file_completed)
        self.worker.error_occurred.connect(self.on_error_occurred)
        self.worker.all_files_completed.connect(self.on_process_finished)
        self.worker.start()

    def on_file_started(self, filename: str):
        """文件开始处理时更新状态"""
        self.file_list.mark_file_status(filename, "processing")
        self.file_list.show_file_progress(filename)

    def on_progress_updated(self, overall: int, current: int, status: str, file_name: str):
        self.status_label.setText(status)
        if file_name:
            self.file_list.show_file_progress(file_name)
            self.file_list.set_file_progress(file_name, current)

    def on_file_completed(self, filename: str, success: bool, message: str):
        if success:
            self.file_list.show_file_progress(filename)
            self.file_list.set_file_progress(filename, 100)
            self.file_list.mark_file_status(filename, "completed")
        else:
            self.file_list.mark_file_status(filename, "error")
        self.logger.info(f"文件处理完成: {filename}, success={success}, message={message}")

    def on_error_occurred(self, title: str, message: str):
        self.logger.error(f"{title}: {message}")
        ModernMessageBox.critical(self, tr("hint"), tr("computer_terrible"))
        self.status_label.setText(tr("error_occurred"))
        self.start_button.setEnabled(True)
        self.start_button.setText(tr("start_button"))

    def on_process_finished(self):
        self.start_button.setEnabled(True)
        self.start_button.setText(tr("start_button"))
        self.status_label.setText(tr("processing_complete"))
        ModernMessageBox.information(self, tr("hint"), tr("all_completed"))
        self._populate_source_language_combo("auto")
        self.config.language = "auto"
        self.config.save()
