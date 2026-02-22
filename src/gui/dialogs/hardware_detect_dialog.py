import logging
from PySide6.QtWidgets import (
    QDialog, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QGraphicsDropShadowEffect, QSizePolicy
)
from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QColor

from src.gui.components.modern_widgets import ModernButton
from src.gui.components.spinner import SpinnerWidget
from src.utils.i18n import tr


class HardwareDetectWorker(QThread):
    completed = Signal(object, object)

    def run(self) -> None:
        try:
            from src.core.system_profiler import SystemProfiler
            from src.utils.config_manager import get_config

            profiler = SystemProfiler()
            recommendation = profiler.get_optimization_recommendation()

            config = get_config()
            config.model_selection = recommendation.get("model_type", "base")
            config.compute_precision = recommendation.get("compute_precision", "int8")
            config.auto_optimization = True
            config.save()

            self.completed.emit(recommendation, None)
        except Exception as e:
            self.completed.emit(None, str(e))


class HardwareDetectDialog(QDialog):
    """启动时硬件检测弹窗（现代卡片风格）"""

    detection_completed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModal(True)

        self.logger = logging.getLogger("voisrt.hardware_detect")
        self._worker = None
        self._recommendation = None
        self._error = None

        self._init_ui()
        self._center_on_parent()

    def _init_ui(self):
        self.container = QFrame(self)
        self.container.setObjectName("detect_dialog_container")
        self.container.setStyleSheet("""
            QFrame#detect_dialog_container {
                background-color: white;
                border: 1px solid #E2E8F0;
                border-radius: 12px;
            }
            QLabel#title_label {
                color: #FFFFFF;
                font-size: 11pt;
                font-weight: bold;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
            }
            QLabel#status_label {
                color: #64748B;
                font-size: 14px;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
            }
        """)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(25)
        shadow.setColor(QColor(0, 0, 0, 50))
        shadow.setOffset(0, 8)
        self.container.setGraphicsEffect(shadow)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.addWidget(self.container)

        container_layout = QVBoxLayout(self.container)
        container_layout.setContentsMargins(28, 28, 28, 28)
        container_layout.setSpacing(20)

        self.title_label = QLabel(tr("hint", lang="en"))
        self.title_label.setObjectName("title_label")
        self.title_label.setAlignment(Qt.AlignCenter)
        container_layout.addWidget(self.title_label)

        self.spinner = SpinnerWidget(self)
        self.spinner.setFixedSize(32, 32)
        self.spinner.hide()
        container_layout.addWidget(self.spinner, alignment=Qt.AlignCenter)

        self.status_label = QLabel(tr("detecting_hardware", lang="en"))
        self.status_label.setObjectName("status_label")
        self.status_label.setAlignment(Qt.AlignCenter)
        container_layout.addWidget(self.status_label)

        self.result_label = QLabel("")
        self.result_label.setObjectName("status_label")
        self.result_label.setAlignment(Qt.AlignCenter)
        self.result_label.setWordWrap(True)
        self.result_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.result_label.hide()
        container_layout.addWidget(self.result_label)

        self.confirm_btn = ModernButton()
        self.confirm_btn.setText(tr("confirm", lang="en"))
        self.confirm_btn.setFixedWidth(120)
        self.confirm_btn.hide()
        self.confirm_btn.clicked.connect(self.accept)
        container_layout.addWidget(self.confirm_btn, alignment=Qt.AlignCenter)

        container_layout.addStretch()

        self.setMinimumWidth(360)
        self.setMinimumHeight(280)
        self.setMaximumWidth(420)
        self.setMaximumHeight(400)

    def _center_on_parent(self):
        if self.parent():
            parent_geo = self.parent().geometry()
            x = parent_geo.x() + (parent_geo.width() - self.width()) // 2
            y = parent_geo.y() + (parent_geo.height() - self.height()) // 2
            self.move(x, y)

    def run_detection(self):
        if self._worker and self._worker.isRunning():
            return

        self._recommendation = None
        self._error = None
        self.result_label.hide()
        self.confirm_btn.hide()

        self.status_label.setText(tr("detecting_hardware", lang="en"))
        self.spinner.start()

        self._worker = HardwareDetectWorker(self)
        self._worker.completed.connect(self._on_worker_completed)
        self._worker.start()

    def _on_worker_completed(self, recommendation, error_message):
        self._recommendation = recommendation
        self._error = error_message
        self._update_ui_for_complete()

    def show_with_animation(self):
        self.show()
        # 自动开始检测
        self.run_detection()

    def _update_ui_for_complete(self):
        self.spinner.stop()
        self.status_label.setText(tr("detection_complete", lang="en"))

        model_display, precision_display = self._get_display_recommendation(lang="en")
        self.result_label.setText(f"Current system maximum: {model_display} + {precision_display}")
        self.result_label.show()

        self.confirm_btn.show()

        self.detection_completed.emit()

    def _get_display_recommendation(self, lang: str = "en"):
        rec = self._recommendation or {}
        model = rec.get("model_type")
        precision = rec.get("compute_precision")

        model_key_map = {
            "medium": "model_turbo",
            "base": "model_base",
        }
        precision_key_map = {
            "int8_float16": "precision_recommended",
            "float16": "precision_high",
            "int8": "precision_performance",
        }

        model_key = model_key_map.get(model)
        precision_key = precision_key_map.get(precision)

        model_display = tr(model_key, lang=lang) if model_key else (str(model) if model else "unknown")
        precision_display = tr(precision_key, lang=lang) if precision_key else (str(precision) if precision else "unknown")
        return model_display, precision_display

    def closeEvent(self, event):
        try:
            if self._worker and self._worker.isRunning():
                self._worker.wait(100)
        except Exception:
            pass
        super().closeEvent(event)
