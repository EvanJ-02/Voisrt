"""
应用程序常量定义。
"""

from pathlib import Path
from typing import Set, Tuple

# 视频文件扩展名
VIDEO_EXTENSIONS: Set[str] = {
    '.mp4', '.avi', '.mov', '.mkv', '.flv', '.wmv', '.webm', '.m4v',
    '.mpg', '.mpeg', '.3gp', '.ts', '.mts', '.m2ts'
}

# 字幕文件扩展名
SUBTITLE_EXTENSIONS: Set[str] = {
    '.srt', '.ass', '.ssa', '.vtt', '.txt', '.lrc'
}

# 音频文件扩展名（可选，未来可能支持）
AUDIO_EXTENSIONS: Set[str] = {
    '.mp3', '.wav', '.flac', '.ogg', '.m4a', '.aac', '.wma'
}

# 支持的文件扩展名（视频 + 音频）
SUPPORTED_MEDIA_EXTENSIONS: Set[str] = VIDEO_EXTENSIONS | AUDIO_EXTENSIONS

# 应用名称和版本
APP_NAME: str = "Voisrt"
APP_VERSION: str = "1.6.0"

# 默认配置
DEFAULT_OUTPUT_DIR_NAME: str = "Voisrt_Output"
DEFAULT_MODEL: str = "medium"
DEFAULT_LANGUAGE: str = "auto"

# Whisper 模型选项
WHISPER_MODELS: Tuple[str, ...] = ("medium", "base")
WHISPER_MODELS_UI: Tuple[str, ...] = ("Medium (正常)", "base (快速)")

# 计算精度选项
COMPUTE_PRECISION_OPTIONS: Tuple[str, ...] = (
    "int8_float16",  # 推荐
    "int8",
    "float16",
)
COMPUTE_PRECISION_OPTIONS_UI: Tuple[str, ...] = (
    "int8_float16 (推荐)",
    "int8",
    "float16",
)

# 语言选项
LANGUAGE_OPTIONS: Tuple[str, ...] = (
    "auto",  # 自动检测
    "zh",    # 中文
    "en",    # 英文
    "ja",    # 日语
    "ko",    # 韩语
    "fr",    # 法语
    "de",    # 德语
    "es",    # 西班牙语
    "ru",    # 俄语
    "pt",    # 葡萄牙语
    "it",    # 意大利语
)
LANGUAGE_OPTIONS_UI: Tuple[str, ...] = (
    "自动检测",
    "中文",
    "英文",
    "日语",
    "韩语",
    "法语",
    "德语",
    "西班牙语",
    "俄语",
    "葡萄牙语",
    "意大利语",
)

# 文件大小常量（字节）
KB: int = 1024
MB: int = KB * 1024
GB: int = MB * 1024
TB: int = GB * 1024

# 日志配置
MAX_LOG_SIZE_BYTES: int = 10 * MB  # 单个日志文件最大10MB
MAX_LOG_BACKUP_COUNT: int = 5      # 最多保留5个备份文件
LOG_TAIL_LINES: int = 2000         # 日志查看器显示的行数

# 路径常量
from .path_utils import get_app_root
PROJECT_ROOT: Path = get_app_root()
FFMPEG_EXE_NAME: str = "ffmpeg.exe"  # Windows
FFMPEG_BIN_NAME: str = "ffmpeg"      # Linux/Mac

def is_video_file(file_path: str) -> bool:
    """
    检查文件是否为视频文件。
    
    Args:
        file_path: 文件路径
        
    Returns:
        是否为视频文件
    """
    from pathlib import Path
    ext = Path(file_path).suffix.lower()
    return ext in VIDEO_EXTENSIONS

def is_media_file(file_path: str) -> bool:
    """
    检查文件是否为支持的媒体文件（视频或音频）。
    
    Args:
        file_path: 文件路径
        
    Returns:
        是否为支持的媒体文件
    """
    from pathlib import Path
    ext = Path(file_path).suffix.lower()
    return ext in SUPPORTED_MEDIA_EXTENSIONS