"""
后台工作线程模块，负责处理视频转写任务。
"""

import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import asdict

from PySide6.QtCore import QThread, Signal, QObject

from src.core.models import VideoFile, ProcessingSettings, ModelType, ComputePrecision
from src.core.workflow_orchestrator import WorkflowOrchestrator, WorkflowResult, WorkflowStatus
from src.core.audio_extractor import AudioExtractor
from src.core.transcriber import Transcriber
from src.core.subtitle_generator import SubtitleGenerator
from src.core.system_profiler import SystemProfiler
from src.utils.config_manager import get_config
from src.utils.constants import WHISPER_MODELS, COMPUTE_PRECISION_OPTIONS, LANGUAGE_OPTIONS
from src.utils.i18n import tr


class ProcessingWorker(QThread):
    """
    处理工作线程，负责在后台执行视频转写任务。
    
    通过信号与主线程通信，实现进度更新和状态反馈。
    """
    
    # 信号定义
    progress_updated = Signal(int, int, str, str)  # 整体进度, 当前文件进度, 状态文本, 当前文件名
    file_started = Signal(str)                # 开始处理文件（文件名）
    file_completed = Signal(str, bool, str)   # 文件处理完成（文件名, 是否成功, 消息）
    all_files_completed = Signal()            # 所有文件处理完成
    error_occurred = Signal(str, str)         # 错误发生（标题, 消息）
    
    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self.logger = logging.getLogger("voisrt.gui.worker")
        
        # 任务数据
        self.video_files: List[Path] = []
        self.settings: Optional[ProcessingSettings] = None
        
        # 工作流组件
        self.audio_extractor: Optional[AudioExtractor] = None
        self.transcriber: Optional[Transcriber] = None
        self.subtitle_generator: Optional[SubtitleGenerator] = None
        self.orchestrator: Optional[WorkflowOrchestrator] = None
        
        # 控制标志
        self._cancelled = False
        self._current_task_index = 0
        self._total_tasks = 0
        
    def set_task_data(self, video_files: List[Path], settings: ProcessingSettings) -> None:
        """
        设置任务数据。
        
        Args:
            video_files: 视频文件路径列表
            settings: 处理设置
        """
        self.video_files = video_files
        self.settings = settings
        self._total_tasks = len(video_files)
        self.logger.info(f"设置任务数据: {len(video_files)} 个文件")
        
    def _initialize_components(self) -> None:
        """初始化工作流组件"""
        config = get_config()
        
        # 初始化音频提取器（注入 FFmpeg 路径）
        ffmpeg_path = config.ffmpeg_path
        ffprobe_path = config.ffprobe_path
        
        self.logger.info(f"使用 FFmpeg 路径: {ffmpeg_path}")
        self.logger.info(f"使用 FFprobe 路径: {ffprobe_path}")
        
        self.audio_extractor = AudioExtractor(
            ffmpeg_path=Path(ffmpeg_path) if ffmpeg_path else None,
            ffprobe_path=Path(ffprobe_path) if ffprobe_path else None
        )
        
        # 初始化转写器和字幕生成器
        self.transcriber = Transcriber()
        self.subtitle_generator = SubtitleGenerator()
        
        # 初始化工作流编排器
        self.orchestrator = WorkflowOrchestrator(
            audio_extractor=self.audio_extractor,
            transcriber=self.transcriber,
            subtitle_generator=self.subtitle_generator
        )
        
    def _map_ui_settings_to_processing(self, settings_dict: Dict[str, Any]) -> ProcessingSettings:
        """
        将 UI 设置映射为 ProcessingSettings。
        
        Args:
            settings_dict: UI 设置字典
            
        Returns:
            ProcessingSettings 对象
        """
        # 模型类型映射
        model_selection = settings_dict.get("model_selection", "medium")
        if model_selection == "medium":
            model_type = ModelType.MEDIUM
        else:
            model_type = ModelType.BASE
            
        # 计算精度映射
        precision_text = settings_dict.get("compute_precision", "int8_float16")
        if "int8_float16" in precision_text:
            compute_precision = ComputePrecision.INT8_FLOAT16
        elif "int8" in precision_text:
            compute_precision = ComputePrecision.INT8
        else:
            compute_precision = ComputePrecision.FLOAT16
            
        # 语言映射
        language = settings_dict.get("language", "auto")
        if language == "自动检测":
            language = "auto"
            
        # 输出目录
        output_dir_str = settings_dict.get("output_path", "")
        output_dir = Path(output_dir_str) if output_dir_str else None
        
        return ProcessingSettings(
            model_type=model_type,
            compute_precision=compute_precision,
            language=language,
            output_original_subtitle=settings_dict.get("output_original", True),
            export_txt=settings_dict.get("export_txt", False),
            output_dir=output_dir
        )
        
    def cancel_processing(self) -> None:
        """取消当前处理任务"""
        self._cancelled = True
        if self.orchestrator:
            self.orchestrator.cancel()
        self.logger.info("处理任务取消请求已发送")
        
    def _update_progress(self, overall_percent: int, current_percent: int, status: str, file_name: str = "") -> None:
        """发射进度更新信号（线程安全）"""
        self.progress_updated.emit(overall_percent, current_percent, status, file_name)
        
    def _handle_task_result(self, video_path: Path, result: WorkflowResult) -> None:
        """处理单个任务结果"""
        success = result.success
        if success:
            message = tr("processing_complete")
        else:
            message = result.error_message if result.error_message else tr("error_occurred")

        if success:
            self.logger.info(f"文件处理成功: {video_path.name}, 耗时: {result.processing_time:.2f}秒")
        else:
            self.logger.error(f"文件处理失败: {video_path.name}, 错误: {message}")

        # 发射文件完成信号
        self.file_completed.emit(video_path.name, success, message)
        
    def run(self) -> None:
        """线程执行函数"""
        try:
            self.logger.info("处理工作线程开始运行")
            self._cancelled = False
            self._current_task_index = 0
            
            # 检查任务数据
            if not self.video_files:
                self.error_occurred.emit("无文件", "请先添加要处理的视频文件")
                return
                
            if not self.settings:
                self.error_occurred.emit("无设置", "处理设置未配置")
                return
                
            # 初始化组件
            self._initialize_components()
            
            # 自动优化：根据系统配置自动调整模型和精度
            config = get_config()
            if config.auto_optimization:
                self.logger.info("自动优化已启用，正在检测系统配置...")
                try:
                    profiler = SystemProfiler()
                    recommendation = profiler.get_optimization_recommendation()
                    
                    # 应用优化建议
                    original_model = self.settings.model_type
                    original_precision = self.settings.compute_precision
                    
                    # 将推荐值转换为枚举
                    if recommendation.get("model_type") == "medium":
                        self.settings.model_type = ModelType.MEDIUM
                    else:
                        self.settings.model_type = ModelType.BASE
                    
                    precision_map = {
                        "int8": ComputePrecision.INT8,
                        "int8_float16": ComputePrecision.INT8_FLOAT16,
                        "float16": ComputePrecision.FLOAT16,
                    }
                    rec_precision = recommendation.get("compute_precision", "int8")
                    self.settings.compute_precision = precision_map.get(rec_precision, ComputePrecision.INT8)
                    
                    self.logger.info(
                        f"自动优化应用成功: 模型 {original_model} -> {self.settings.model_type}, "
                        f"精度 {original_precision} -> {self.settings.compute_precision}, "
                        f"原因: {recommendation.get('reason', 'N/A')}"
                    )
                except Exception as e:
                    self.logger.warning(f"自动优化失败，将使用用户配置: {e}")
            else:
                self.logger.info("自动优化已禁用，使用用户配置")
            
            # 处理每个文件
            for i, video_path in enumerate(self.video_files):
                if self._cancelled:
                    self.logger.info("处理任务已被取消")
                    break
                    
                # 更新当前任务索引
                self._current_task_index = i
                
                # 计算整体进度
                overall_percent = int((i / self._total_tasks) * 100) if self._total_tasks > 0 else 0

                # 发射文件开始信号
                self.file_started.emit(video_path.name)
                self._update_progress(overall_percent, 0, tr("processing_start"), video_path.name)

                # 定义进度回调
                def on_file_progress(p: float):
                    if self._cancelled:
                        return
                    current_p = int(p * 100)
                    # 计算更平滑的总体进度
                    # 总体进度 = (已完成文件数 + 当前文件进度) / 总文件数
                    real_overall = int(((i + p) / self._total_tasks) * 100)
                    self._update_progress(real_overall, current_p, tr("processing"), video_path.name)

                # 处理单个视频文件
                try:
                    result = self.orchestrator.process_video(
                        video_path,
                        self.settings,
                        progress_callback=on_file_progress
                    )
                    self._handle_task_result(video_path, result)

                    if result.success:
                        self._update_progress(overall_percent, 100, tr("processing_done"), video_path.name)
                    else:
                        self._update_progress(overall_percent, 0, tr("processing_failed"), video_path.name)

                except Exception as e:
                    self.logger.exception(f"处理文件时发生异常: {video_path}")
                    self.file_completed.emit(video_path.name, False, str(e))

                    # 发射错误信号
                    self.error_occurred.emit("处理失败", f"处理文件 {video_path.name} 时发生错误: {e}")

                # 短暂暂停，避免 UI 更新过快
                self.msleep(50)

            # 所有文件处理完成
            if not self._cancelled:
                self.logger.info("所有文件处理完成")
                self._update_progress(100, 100, tr("all_completed"), "")
                self.all_files_completed.emit()
            else:
                self.logger.info("处理任务已被取消")
                self._update_progress(0, 0, tr("task_cancelled"), "")
                
        except Exception as e:
            self.logger.exception(f"工作线程发生未捕获异常: {e}")
            self.error_occurred.emit("工作线程错误", f"工作线程发生未捕获异常: {e}")
            
        finally:
            # 清理资源
            self._cleanup()
            
    def _cleanup(self) -> None:
        """清理资源"""
        if self.orchestrator:
            self.orchestrator.cleanup()
            
        self.logger.debug("工作线程资源已清理")
        
    def get_current_progress(self) -> tuple[int, int, str]:
        """
        获取当前进度（用于主线程查询）。
        
        Returns:
            (整体进度百分比, 当前文件进度百分比, 状态文本)
        """
        if self._total_tasks == 0:
            return 0, 0, "等待开始"
            
        overall = int((self._current_task_index / self._total_tasks) * 100) if self._total_tasks > 0 else 0
        return overall, 0, f"正在处理第 {self._current_task_index + 1} 个文件"
