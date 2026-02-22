from dataclasses import dataclass, field
from datetime import timedelta
from enum import Enum
from pathlib import Path
from typing import List, Optional, Dict, Any


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    EXTRACTING_AUDIO = "extracting_audio"
    TRANSCRIBING = "transcribing"
    TRANSLATING = "translating"
    GENERATING_SUBTITLES = "generating_subtitles"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ModelType(str, Enum):
    """模型类型枚举"""
    MEDIUM = "medium"
    BASE = "base"


class ComputePrecision(str, Enum):
    """计算精度枚举"""
    INT8 = "int8"
    FLOAT16 = "float16"
    INT8_FLOAT16 = "int8_float16"


@dataclass
class SubtitleSegment:
    """字幕片段"""
    index: int
    start: timedelta
    end: timedelta
    text: str

    def to_srt(self) -> str:
        """转换为 SRT 格式字符串"""
        def format_timedelta(td: timedelta) -> str:
            total_seconds = int(td.total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            seconds = total_seconds % 60
            milliseconds = int(td.microseconds / 1000)
            return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"

        start_str = format_timedelta(self.start)
        end_str = format_timedelta(self.end)
        return f"{self.index}\n{start_str} --> {end_str}\n{self.text}\n"


@dataclass
class VideoFile:
    """视频文件信息"""
    path: Path
    size: int = 0  # 字节
    duration: Optional[float] = None  # 秒
    audio_path: Optional[Path] = None  # 提取的音频临时文件路径
    detected_language: Optional[str] = None

    @property
    def filename(self) -> str:
        """返回文件名（不含扩展名）"""
        return self.path.stem

    @property
    def extension(self) -> str:
        """返回文件扩展名"""
        return self.path.suffix

    @property
    def size_mb(self) -> float:
        """返回文件大小（MB）"""
        return self.size / (1024 * 1024)


@dataclass
class ProcessingTask:
    """处理任务"""
    video: VideoFile
    status: TaskStatus = TaskStatus.PENDING
    progress: float = 0.0  # 0.0 到 1.0
    message: str = ""
    error: Optional[str] = None
    output_files: Dict[str, Path] = field(default_factory=dict)  # 类型 -> 路径

    def update_status(self, status: TaskStatus, message: str = "", progress: float = None):
        """更新任务状态"""
        self.status = status
        self.message = message
        if progress is not None:
            self.progress = progress

    def add_output_file(self, file_type: str, path: Path):
        """添加输出文件"""
        self.output_files[file_type] = path


@dataclass
class ProcessingSettings:
    """处理设置"""
    model_type: ModelType = ModelType.MEDIUM
    compute_precision: ComputePrecision = ComputePrecision.INT8_FLOAT16
    language: str = "auto"  # "auto" 或语言代码
    output_original_subtitle: bool = True
    export_txt: bool = True
    output_dir: Optional[Path] = None  # 如果为 None，使用默认逻辑

    @classmethod
    def from_config(cls, config: Dict[str, Any]) -> "ProcessingSettings":
        """从配置字典创建 ProcessingSettings"""
        model_type = ModelType(config.get("model_selection", "medium"))
        compute_precision = ComputePrecision(config.get("compute_precision", "int8_float16"))
        language = config.get("language", "auto")
        output_original_subtitle = config.get("output_original_subtitle", True)
        export_txt = config.get("export_txt", True)
        output_dir_str = config.get("output_path", "")
        output_dir = Path(output_dir_str) if output_dir_str else None

        return cls(
            model_type=model_type,
            compute_precision=compute_precision,
            language=language,
            output_original_subtitle=output_original_subtitle,
            export_txt=export_txt,
            output_dir=output_dir,
        )


@dataclass
class ProcessingResult:
    """处理结果"""
    task: ProcessingTask
    success: bool
    duration: float  # 处理总时长（秒）
    subtitle_segments: Optional[List[SubtitleSegment]] = None
    translated_segments: Optional[List[SubtitleSegment]] = None


if __name__ == "__main__":
    # 测试数据模型
    video = VideoFile(
        path=Path("test.mp4"),
        size=1024 * 1024 * 10,  # 10 MB
        duration=120.5,  # 2分钟
    )
    print(f"视频文件: {video.filename}，大小: {video.size_mb:.2f} MB")

    task = ProcessingTask(video=video)
    task.update_status(TaskStatus.EXTRACTING_AUDIO, "正在提取音频", 0.2)
    print(f"任务状态: {task.status}，进度: {task.progress}，消息: {task.message}")

    segment = SubtitleSegment(
        index=1,
        start=timedelta(seconds=0),
        end=timedelta(seconds=5.5),
        text="Hello, world!"
    )
    print("SRT 格式:")
    print(segment.to_srt())

    settings = ProcessingSettings()
    print(f"模型类型: {settings.model_type}，计算精度: {settings.compute_precision}")