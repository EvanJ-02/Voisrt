import subprocess
import tempfile
import shutil
import json
import sys
from pathlib import Path
from typing import Optional, Tuple, Dict, Any
import logging

from .models import VideoFile


class AudioExtractor:
    """
    音频提取器，使用 FFmpeg 从视频文件中提取 16kHz 单声道 WAV 音频。
    """

    def __init__(self, ffmpeg_path: Optional[Path] = None, ffprobe_path: Optional[Path] = None):
        """
        初始化音频提取器。

        Args:
            ffmpeg_path: FFmpeg 可执行文件路径。如果为 None，则尝试在项目根目录或系统 PATH 中查找。
            ffprobe_path: FFprobe 可执行文件路径。如果为 None，则尝试在项目根目录或系统 PATH 中查找。
        """
        self.ffmpeg_path = self._find_ffmpeg(ffmpeg_path, "ffmpeg")
        self.ffprobe_path = self._find_ffmpeg(ffprobe_path, "ffprobe")
        self.logger = logging.getLogger("voisrt.audio_extractor")

    def _get_subprocess_flags(self) -> int:
        """
        获取 subprocess 的创建标志。
        在 Windows 上，使用 CREATE_NO_WINDOW 标志来隐藏控制台窗口。
        """
        if sys.platform == "win32":
            return subprocess.CREATE_NO_WINDOW
        return 0

    def _find_ffmpeg(self, user_path: Optional[Path], executable: str) -> Path:
        """
        查找 FFmpeg 或 FFprobe 可执行文件。

        优先级：
        1. 用户提供的路径
        2. 项目根目录下的可执行文件
        3. 系统 PATH 中的可执行文件

        Args:
            user_path: 用户提供的路径
            executable: 可执行文件名称（'ffmpeg' 或 'ffprobe'）

        Returns:
            可执行文件路径

        Raises:
            FileNotFoundError: 找不到可执行文件
        """
        if user_path and user_path.is_file():
            return user_path

        # 检查项目根目录
        project_root = Path(__file__).parent.parent.parent
        exe_in_root = project_root / f"{executable}.exe"
        if exe_in_root.is_file():
            return exe_in_root

        # 检查系统 PATH
        which_cmd = shutil.which(executable)
        if which_cmd:
            return Path(which_cmd)

        raise FileNotFoundError(f"找不到 {executable} 可执行文件")

    def get_video_info(self, video_path: Path) -> Tuple[float, int]:
        """
        获取视频时长（秒）和文件大小（字节）。

        Args:
            video_path: 视频文件路径

        Returns:
            (duration_seconds, file_size_bytes)

        Raises:
            subprocess.CalledProcessError: FFprobe 执行失败
            ValueError: 无法解析输出
        """
        cmd = [
            str(self.ffprobe_path),
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "format=duration,size",
            "-of", "json",
            str(video_path)
        ]

        self.logger.debug(f"执行 FFprobe 命令: {' '.join(cmd)}")
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            creationflags=self._get_subprocess_flags()
        )
        
        try:
            data = json.loads(result.stdout)
            format_info = data.get("format", {})
            duration = float(format_info.get("duration", 0))
            size = int(format_info.get("size", 0))
            
            if duration <= 0 or size <= 0:
                self.logger.warning(f"从JSON解析到的值异常: duration={duration}, size={size}")
                # 尝试从文件系统获取大小
                if size <= 0 and video_path.exists():
                    size = video_path.stat().st_size
                    self.logger.info(f"使用文件系统获取大小: {size}")
                
                return duration, size
                
            return duration, size

        except json.JSONDecodeError as e:
            self.logger.warning(f"FFprobe JSON 输出解析失败: {e}，尝试使用回退解析")
            try:
                # 重新运行命令，使用简单的文本格式
                cmd_fallback = [
                    str(self.ffprobe_path),
                    "-v", "error",
                    "-select_streams", "v:0",
                    "-show_entries", "format=duration,size",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    str(video_path)
                ]
                self.logger.debug(f"执行回退 FFprobe 命令: {' '.join(cmd_fallback)}")
                result_fallback = subprocess.run(
                    cmd_fallback,
                    capture_output=True,
                    text=True,
                    check=True,
                    creationflags=self._get_subprocess_flags()
                )
                return self._fallback_parse_ffprobe_output(result_fallback.stdout)
            except Exception as fallback_e:
                self.logger.error(f"回退解析也失败: {fallback_e}")
                raise ValueError(f"无法解析视频信息: {e}") from fallback_e
        except Exception as e:
            self.logger.error(f"获取视频信息时发生错误: {e}")
            raise
    
    def _fallback_parse_ffprobe_output(self, output: str) -> Tuple[float, int]:
        """备选方案：解析默认文本格式输出（保持向后兼容）"""
        lines = output.strip().split()
        if len(lines) >= 2:
            try:
                duration = float(lines[0])
                size = int(lines[1])
                return duration, size
            except (ValueError, IndexError) as e:
                raise ValueError(f"无法解析 FFprobe 输出: {output}") from e
        else:
            raise ValueError(f"无法解析 FFprobe 输出: {output}")

    def extract_audio(
        self,
        video_path: Path,
        output_dir: Optional[Path] = None,
        sample_rate: int = 16000,
        channels: int = 1
    ) -> Path:
        """
        从视频文件中提取音频，保存为 WAV 格式。

        Args:
            video_path: 视频文件路径
            output_dir: 输出目录。如果为 None，则使用临时目录。
            sample_rate: 采样率（Hz），默认 16000
            channels: 声道数，默认 1（单声道）

        Returns:
            提取的音频文件路径

        Raises:
            subprocess.CalledProcessError: FFmpeg 执行失败
        """
        if output_dir is None:
            output_dir = Path(tempfile.mkdtemp(prefix="voisrt_audio_"))
        else:
            output_dir.mkdir(parents=True, exist_ok=True)

        audio_filename = f"{video_path.stem}_audio.wav"
        audio_path = output_dir / audio_filename

        cmd = [
            str(self.ffmpeg_path),
            "-i", str(video_path),
            "-vn",  # 忽略视频流
            "-acodec", "pcm_s16le",  # 16-bit PCM
            "-ar", str(sample_rate),  # 采样率
            "-ac", str(channels),  # 声道数
            "-y",  # 覆盖输出文件
            str(audio_path)
        ]

        self.logger.info(f"提取音频: {video_path.name} -> {audio_path}")
        self.logger.debug(f"FFmpeg 命令: {' '.join(cmd)}")

        try:
            subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
                creationflags=self._get_subprocess_flags()
            )
        except subprocess.CalledProcessError as e:
            self.logger.error(f"音频提取失败: {e.stderr}")
            raise

        # 验证输出文件是否存在且非空
        if not audio_path.is_file() or audio_path.stat().st_size == 0:
            raise RuntimeError(f"音频文件未成功生成: {audio_path}")

        self.logger.info(f"音频提取完成: {audio_path} ({audio_path.stat().st_size} 字节)")
        return audio_path

    def extract_audio_for_video(self, video: VideoFile, output_dir: Optional[Path] = None) -> Path:
        """
        为 VideoFile 对象提取音频。

        Args:
            video: VideoFile 对象
            output_dir: 输出目录

        Returns:
            提取的音频文件路径
        """
        audio_path = self.extract_audio(video.path, output_dir)
        video.audio_path = audio_path
        return audio_path

    def cleanup_audio_files(self, *audio_paths: Path) -> None:
        """
        清理音频文件及其父目录（如果是临时目录）。

        Args:
            *audio_paths: 要清理的音频文件路径
        """
        for audio_path in audio_paths:
            if audio_path.is_file():
                try:
                    audio_path.unlink()
                    self.logger.debug(f"已删除音频文件: {audio_path}")
                except OSError as e:
                    self.logger.warning(f"删除音频文件失败 {audio_path}: {e}")

                # 如果父目录是临时目录且为空，则删除
                parent = audio_path.parent
                if parent.name.startswith("voisrt_audio_") and not any(parent.iterdir()):
                    try:
                        parent.rmdir()
                        self.logger.debug(f"已删除临时目录: {parent}")
                    except OSError:
                        pass


if __name__ == "__main__":
    # 测试音频提取器
    import sys
    from pathlib import Path

    # 配置日志
    logging.basicConfig(level=logging.DEBUG)

    if len(sys.argv) < 2:
        print("用法: python audio_extractor.py <视频文件路径>")
        sys.exit(1)

    video_path = Path(sys.argv[1])
    if not video_path.is_file():
        print(f"文件不存在: {video_path}")
        sys.exit(1)

    extractor = AudioExtractor()
    try:
        duration, size = extractor.get_video_info(video_path)
        print(f"视频信息 - 时长: {duration:.2f} 秒, 大小: {size} 字节")

        audio_path = extractor.extract_audio(video_path)
        print(f"音频提取成功: {audio_path}")
        print(f"音频文件大小: {audio_path.stat().st_size} 字节")

        # 清理
        extractor.cleanup_audio_files(audio_path)
        print("测试完成")
    except Exception as e:
        print(f"测试失败: {e}")
        sys.exit(1)