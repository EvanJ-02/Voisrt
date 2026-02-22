import logging
import sys
import threading
import time
from pathlib import Path
from typing import Optional, Dict, Any, Callable
from dataclasses import dataclass, field
from enum import Enum

from .models import VideoFile, ProcessingTask, TaskStatus, ProcessingSettings
from .audio_extractor import AudioExtractor
from .transcriber import Transcriber
from .subtitle_generator import SubtitleGenerator
from ..utils import path_utils


class WorkflowStatus(str, Enum):
    """工作流状态枚举"""
    IDLE = "idle"
    PROCESSING = "processing"
    PAUSED = "paused"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class WorkflowResult:
    """工作流执行结果"""
    task: ProcessingTask
    success: bool
    error_message: Optional[str] = None
    output_files: Dict[str, Path] = field(default_factory=dict)
    processing_time: float = 0.0  # 秒


class WorkflowOrchestrator:
    """
    工作流编排器，负责协调音频提取、转写、字幕生成的全流程。
    支持任务取消与临时文件清理。
    """

    def __init__(
        self,
        audio_extractor: Optional[AudioExtractor] = None,
        transcriber: Optional[Transcriber] = None,
        subtitle_generator: Optional[SubtitleGenerator] = None
    ):
        """
        初始化工作流编排器。

        Args:
            audio_extractor: 音频提取器实例。如果为 None，则创建新实例。
            transcriber: 转写器实例。如果为 None，则创建新实例。
            subtitle_generator: 字幕生成器实例。如果为 None，则创建新实例。
        """
        self.audio_extractor = audio_extractor or AudioExtractor()
        self.transcriber = transcriber or Transcriber()
        self.subtitle_generator = subtitle_generator or SubtitleGenerator()

        self.logger = logging.getLogger("voisrt.workflow")
        self._status = WorkflowStatus.IDLE
        self._current_task: Optional[ProcessingTask] = None
        self._cancelled = False
        self._lock = threading.RLock()

    @property
    def status(self) -> WorkflowStatus:
        """获取当前工作流状态"""
        with self._lock:
            return self._status

    @property
    def current_task(self) -> Optional[ProcessingTask]:
        """获取当前处理任务"""
        with self._lock:
            return self._current_task

    def cancel(self) -> bool:
        """
        取消当前正在执行的任务。

        Returns:
            取消成功返回 True，否则返回 False
        """
        with self._lock:
            if self._status not in (WorkflowStatus.PROCESSING, WorkflowStatus.PAUSED):
                return False

            self._cancelled = True
            self._status = WorkflowStatus.CANCELLED
            self.logger.info("任务取消请求已发送")

            # 更新任务状态
            if self._current_task:
                self._current_task.update_status(
                    TaskStatus.CANCELLED,
                    "任务已被用户取消"
                )

            return True

    def _update_task_progress(
        self,
        status: TaskStatus,
        message: str,
        progress: Optional[float] = None
    ) -> None:
        """更新当前任务的进度"""
        with self._lock:
            if self._current_task:
                self._current_task.update_status(status, message, progress)

    def _cleanup_temp_files(self, *file_paths: Path) -> None:
        """清理临时文件"""
        for file_path in file_paths:
            if file_path and file_path.exists():
                try:
                    if file_path.is_file():
                        file_path.unlink()
                        self.logger.debug(f"已删除临时文件: {file_path}")
                    elif file_path.is_dir():
                        # 如果是临时目录且为空，则删除
                        if not any(file_path.iterdir()):
                            file_path.rmdir()
                            self.logger.debug(f"已删除临时目录: {file_path}")
                except OSError as e:
                    self.logger.warning(f"删除临时文件失败 {file_path}: {e}")

    def _get_output_dir(self, settings: ProcessingSettings, video_stem: str) -> Path:
        """
        根据设置确定输出目录。
        优先级：用户自定义目录 > 安装目录 Output > 用户文档目录

        Args:
            settings: 处理设置
            video_stem: 视频文件主干名

        Returns:
            输出目录路径
        """
        # 如果用户指定了输出目录，则使用该目录
        if settings.output_dir:
            output_dir = settings.output_dir
            self.logger.info(f"使用用户自定义输出目录: {output_dir}")
            return output_dir

        # 否则使用默认逻辑（这里简化处理，实际应按照V3文档实现）
        # 暂时使用应用程序根目录下的 Output 目录
        app_root = path_utils.get_app_root()
        output_dir = app_root / "Output"

        # 尝试创建输出目录
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            self.logger.info(f"使用默认输出目录: {output_dir}")
            return output_dir
        except OSError as e:
            self.logger.warning(f"无法创建默认输出目录 {output_dir}: {e}")
            # 回退到用户文档目录
            user_docs = Path.home() / "Documents" / "Voisrt" / "Output"
            user_docs.mkdir(parents=True, exist_ok=True)
            self.logger.info(f"回退到用户文档目录: {user_docs}")
            return user_docs

    def process_video(
        self,
        video_path: Path,
        settings: ProcessingSettings,
        progress_callback: Optional[Callable[[float], None]] = None
    ) -> WorkflowResult:
        """
        处理单个视频文件。

        Args:
            video_path: 视频文件路径
            settings: 处理设置
            progress_callback: 进度回调函数，接收 0.0-1.0 的浮点数

        Returns:
            工作流执行结果
        """
        start_time = time.time()
        result = WorkflowResult(
            task=None,
            success=False,
            output_files={}
        )

        # 检查取消标志
        if self._cancelled:
            self.logger.warning("任务已被取消，不再处理新视频")
            result.error_message = "任务已被取消"
            return result

        with self._lock:
            if self._status in (WorkflowStatus.PROCESSING, WorkflowStatus.PAUSED):
                self.logger.error("工作流正在运行中，无法处理新任务")
                result.error_message = "工作流正在运行中，无法处理新任务"
                return result
            self._status = WorkflowStatus.PROCESSING
            self._cancelled = False

        # 创建任务对象
        video = VideoFile(
            path=video_path,
            size=video_path.stat().st_size
        )
        task = ProcessingTask(video=video)
        self._current_task = task
        result.task = task

        try:
            # 步骤1：获取视频信息
            if progress_callback:
                progress_callback(0.05)
            self._update_task_progress(
                TaskStatus.PROCESSING,
                "正在获取视频信息",
                0.05
            )
            try:
                duration, size = self.audio_extractor.get_video_info(video_path)
                video.duration = duration
                video.size = size
                self.logger.info(f"视频信息 - 时长: {duration:.2f}秒，大小: {size}字节")
            except Exception as e:
                self.logger.error(f"获取视频信息失败: {e}")
                raise

            # 步骤2：提取音频
            if progress_callback:
                progress_callback(0.15)
            self._update_task_progress(
                TaskStatus.EXTRACTING_AUDIO,
                "正在提取音频",
                0.15
            )
            try:
                audio_path = self.audio_extractor.extract_audio_for_video(video)
                self.logger.info(f"音频提取成功: {audio_path}")
            except Exception as e:
                self.logger.error(f"音频提取失败: {e}")
                raise

            # 检查取消标志
            if self._cancelled:
                raise RuntimeError("任务已被用户取消")

            # 步骤3：语音转写
            self._update_task_progress(
                TaskStatus.TRANSCRIBING,
                "正在转写语音",
                0.4
            )
            try:
                # 定义转写进度回调适配器
                def on_transcribe_progress(p: float):
                    if progress_callback:
                        # 转写阶段占总进度的 70% (0.15 - 0.85)
                        total_progress = 0.15 + (p * 0.70)
                        progress_callback(total_progress)
                        
                skip_verification = getattr(sys, 'frozen', False)
                transcription_result = self.transcriber.transcribe_audio(
                    audio_path=audio_path,
                    model_type=settings.model_type,
                    compute_precision=settings.compute_precision,
                    language=settings.language,
                    translate_to_english=True,  # 始终翻译为英文（强制英文字幕）
                    vad_filter=True,
                    skip_verification=skip_verification,
                    progress_callback=on_transcribe_progress
                )
                video.detected_language = transcription_result.get("language")
                self.logger.info(f"语音转写成功，检测到语言: {video.detected_language}")
            except Exception as e:
                self.logger.error(f"语音转写失败: {e}")
                raise

            # 检查取消标志
            if self._cancelled:
                raise RuntimeError("任务已被用户取消")

            # 步骤4：生成字幕
            if progress_callback:
                progress_callback(0.90)
            self._update_task_progress(
                TaskStatus.GENERATING_SUBTITLES,
                "正在生成字幕",
                0.8
            )
            try:
                output_dir = self._get_output_dir(settings, video.filename)
                output_files = self.subtitle_generator.generate_subtitles_from_transcription(
                    transcription_result=transcription_result,
                    video_stem=video.filename,
                    output_dir=output_dir,
                    output_original=settings.output_original_subtitle,
                    export_txt=settings.export_txt,
                    language_code=video.detected_language
                )

                # 将输出文件添加到任务中
                for file_type, file_path in output_files.items():
                    task.add_output_file(file_type, file_path)
                    result.output_files[file_type] = file_path

                self.logger.info(f"字幕生成成功: {len(output_files)} 个文件")
            except Exception as e:
                self.logger.error(f"字幕生成失败: {e}")
                raise

            # 步骤5：清理临时文件
            if progress_callback:
                progress_callback(0.95)
            self._update_task_progress(
                TaskStatus.COMPLETED,
                "正在清理临时文件",
                0.95
            )
            self._cleanup_temp_files(audio_path)

            # 更新任务状态
            if progress_callback:
                progress_callback(1.0)
            self._update_task_progress(
                TaskStatus.COMPLETED,
                "处理完成",
                1.0
            )

            # 计算处理时间
            processing_time = time.time() - start_time
            result.processing_time = processing_time
            result.success = True

            self.logger.info(f"视频处理完成: {video_path.name}，耗时: {processing_time:.2f}秒")

        except Exception as e:
            # 处理失败
            processing_time = time.time() - start_time
            result.processing_time = processing_time
            result.success = False
            result.error_message = str(e)

            # 更新任务状态
            error_msg = f"处理失败: {e}"
            self._update_task_progress(
                TaskStatus.FAILED,
                error_msg,
                0.0
            )

            self.logger.error(f"视频处理失败: {video_path.name}，错误: {e}")

            # 清理临时文件（即使失败也尝试清理）
            if 'audio_path' in locals():
                self._cleanup_temp_files(audio_path)

        finally:
            with self._lock:
                if self._cancelled:
                    self._status = WorkflowStatus.CANCELLED
                else:
                    self._status = WorkflowStatus.IDLE

                # 清理当前任务引用
                self._current_task = None

        return result

    def cleanup(self):
        """清理所有资源"""
        with self._lock:
            self._cancelled = True
            self._status = WorkflowStatus.IDLE
            self._current_task = None

        # 清理各个组件的资源
        self.transcriber.cleanup()
        self.logger.debug("工作流编排器已清理")


if __name__ == "__main__":
    # 测试工作流编排器
    import sys
    from pathlib import Path
    import tempfile
    import shutil

    logging.basicConfig(level=logging.DEBUG)

    # 创建测试视频文件（模拟）
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        
        # 创建一个模拟的短音频文件（用于测试）
        test_audio = tmpdir_path / "test_audio.wav"
        test_audio.write_bytes(b"dummy audio data")
        
        # 创建一个模拟的视频文件（实际不包含真实视频数据）
        test_video = tmpdir_path / "test_video.mp4"
        test_video.write_bytes(b"dummy video data")
        
        # 由于没有真实的视频文件，我们跳过实际的音频提取和转写
        # 这里仅演示工作流的结构化调用
        print("测试工作流编排器...")
        
        orchestrator = WorkflowOrchestrator()
        settings = ProcessingSettings(
            model_type=ModelType.MEDIUM,
            compute_precision=ComputePrecision.INT8_FLOAT16,
            language="auto",
            output_original_subtitle=True,
            export_txt=True
        )
        
        try:
            # 尝试处理（会失败，因为没有真实视频文件）
            result = orchestrator.process_video(test_video, settings)
            print(f"处理结果: 成功={result.success}")
            if result.task:
                print(f"任务状态: {result.task.status}")
                print(f"任务消息: {result.task.message}")
        except Exception as e:
            print(f"工作流执行异常（预期中）: {e}")
        
        # 测试取消功能
        print("\n测试取消功能...")
        orchestrator.cancel()
        print(f"取消后状态: {orchestrator.status}")
        
        orchestrator.cleanup()
        print("工作流测试完成")
