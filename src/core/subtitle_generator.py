import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import timedelta

from .models import SubtitleSegment


class SubtitleGenerator:
    """
    字幕生成器，负责将转写结果转换为 SRT 字幕文件和纯文本 TXT 文件。
    """

    def __init__(self):
        self.logger = logging.getLogger("voisrt.subtitle_generator")

    @staticmethod
    def segments_to_subtitle_segments(
        segments: List[Dict[str, Any]],
        base_time: timedelta = timedelta(seconds=0)
    ) -> List[SubtitleSegment]:
        """
        将转写结果的分段列表转换为 SubtitleSegment 对象列表。

        Args:
            segments: 转写结果分段列表，每个分段应包含 'start', 'end', 'text' 键
            base_time: 基础时间偏移量（用于调整所有时间戳）

        Returns:
            SubtitleSegment 对象列表
        """
        subtitle_segments = []
        for i, seg in enumerate(segments, start=1):
            try:
                start = timedelta(seconds=seg["start"]) + base_time
                end = timedelta(seconds=seg["end"]) + base_time
                text = seg["text"].strip()

                # 确保文本不为空
                if not text:
                    continue

                subtitle_segments.append(SubtitleSegment(
                    index=i,
                    start=start,
                    end=end,
                    text=text
                ))
            except (KeyError, TypeError, ValueError) as e:
                logging.warning(f"无法处理分段 {i}: {seg}，错误: {e}")
                continue

        return subtitle_segments

    def generate_srt_content(self, subtitle_segments: List[SubtitleSegment]) -> str:
        """
        生成 SRT 文件内容。

        Args:
            subtitle_segments: SubtitleSegment 对象列表

        Returns:
            SRT 格式的字符串
        """
        if not subtitle_segments:
            return ""

        srt_lines = []
        for segment in subtitle_segments:
            srt_lines.append(segment.to_srt())

        return "\n".join(srt_lines).strip()

    def generate_txt_content(self, subtitle_segments: List[SubtitleSegment]) -> str:
        """
        生成纯文本 TXT 文件内容（无时间戳，仅文本）。

        Args:
            subtitle_segments: SubtitleSegment 对象列表

        Returns:
            纯文本字符串
        """
        if not subtitle_segments:
            return ""

        text_lines = [segment.text.strip() for segment in subtitle_segments]
        return "\n".join(text_lines).strip()

    def save_srt_file(
        self,
        subtitle_segments: List[SubtitleSegment],
        output_path: Path,
        encoding: str = "utf-8-sig"
    ) -> bool:
        """
        保存 SRT 文件。

        Args:
            subtitle_segments: SubtitleSegment 对象列表
            output_path: 输出文件路径
            encoding: 文件编码（默认使用 utf-8-sig 以兼容 Windows 应用）

        Returns:
            保存成功返回 True，否则返回 False
        """
        try:
            # 解决文件名冲突
            resolved_path = self.resolve_filename_conflict(output_path)
            if resolved_path != output_path:
                self.logger.info(f"检测到文件名冲突，已将文件重命名为: {resolved_path.name}")
            
            content = self.generate_srt_content(subtitle_segments)
            resolved_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(resolved_path, "w", encoding=encoding) as f:
                f.write(content)

            self.logger.info(f"SRT 文件已保存: {resolved_path} ({len(subtitle_segments)} 个分段)")
            return True

        except Exception as e:
            self.logger.error(f"保存 SRT 文件失败 {resolved_path}: {e}")
            return False

    def save_txt_file(
        self,
        subtitle_segments: List[SubtitleSegment],
        output_path: Path,
        encoding: str = "utf-8-sig"
    ) -> bool:
        """
        保存纯文本 TXT 文件。

        Args:
            subtitle_segments: SubtitleSegment 对象列表
            output_path: 输出文件路径
            encoding: 文件编码（默认使用 utf-8-sig 以兼容 Windows 应用）

        Returns:
            保存成功返回 True，否则返回 False
        """
        try:
            # 解决文件名冲突
            resolved_path = self.resolve_filename_conflict(output_path)
            if resolved_path != output_path:
                self.logger.info(f"检测到文件名冲突，已将文件重命名为: {resolved_path.name}")
            
            content = self.generate_txt_content(subtitle_segments)
            resolved_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(resolved_path, "w", encoding=encoding) as f:
                f.write(content)

            self.logger.info(f"TXT 文件已保存: {resolved_path} ({len(subtitle_segments)} 个分段)")
            return True

        except Exception as e:
            self.logger.error(f"保存 TXT 文件失败 {resolved_path}: {e}")
            return False

    def generate_subtitles_from_transcription(
        self,
        transcription_result: Dict[str, Any],
        video_stem: str,
        output_dir: Path,
        output_original: bool = True,
        export_txt: bool = True,
        language_code: Optional[str] = None
    ) -> Dict[str, Path]:
        """
        从转写结果生成字幕文件。

        Args:
            transcription_result: 转写结果字典（来自 Transcriber.transcribe_audio）
            video_stem: 视频文件的主干名（不含扩展名）
            output_dir: 输出目录
            output_original: 是否输出原语言字幕
            export_txt: 是否导出纯文本文件
            language_code: 原语言代码（如果为 None，则使用检测到的语言）

        Returns:
            字典，键为文件类型，值为输出文件路径。可能包含的键：
            - "srt_original": 原语言 SRT 文件路径（如果 output_original=True）
            - "txt_original": 原语言 TXT 文件路径（如果 export_txt=True）
            - "srt_english": 英文 SRT 文件路径（如果有翻译结果）
            - "txt_english": 英文 TXT 文件路径（如果有翻译结果且 export_txt=True）
        """
        output_files = {}
        
        # 确定原语言代码
        if language_code is None:
            language_code = transcription_result.get("language", "unknown")
        
        # 当原语言是英语时，跳过原语言输出，避免与英文字幕重复
        skip_original_for_english = (language_code == "en")
        
        # 处理原语言字幕
        original_segments = transcription_result.get("segments", [])
        if original_segments and output_original and not skip_original_for_english:
            original_subtitle_segments = self.segments_to_subtitle_segments(original_segments)
            
            if original_subtitle_segments:
                # 原语言 SRT 文件
                srt_filename = f"{video_stem}_{language_code}.srt"
                srt_path = output_dir / srt_filename
                if self.save_srt_file(original_subtitle_segments, srt_path):
                    output_files["srt_original"] = srt_path
                
                # 原语言 TXT 文件
                if export_txt:
                    txt_filename = f"{video_stem}_{language_code}.txt"
                    txt_path = output_dir / txt_filename
                    if self.save_txt_file(original_subtitle_segments, txt_path):
                        output_files["txt_original"] = txt_path
        
        # 处理英文翻译字幕（强制生成）
        # 获取英文内容：优先使用翻译结果，如果原语言是英语则使用原语言分段
        english_segments = None
        translation_segments = transcription_result.get("translation")
        
        if translation_segments:
            # 有翻译结果，使用翻译
            english_segments = translation_segments
            self.logger.debug("使用翻译结果生成英文字幕")
        elif language_code == "en":
            # 原语言是英语，使用原语言分段
            english_segments = original_segments
            self.logger.debug("原语言为英语，使用原语言分段生成英文字幕")
        else:
            # 没有翻译结果且原语言不是英语，记录警告但仍尝试使用原语言分段
            self.logger.warning("没有可用的英文翻译结果，且原语言不是英语，将使用原语言分段生成英文字幕")
            english_segments = original_segments
        
        if english_segments:
            english_subtitle_segments = self.segments_to_subtitle_segments(english_segments)
            
            if english_subtitle_segments:
                # 英文 SRT 文件（强制生成）
                srt_en_filename = f"{video_stem}_en.srt"
                srt_en_path = output_dir / srt_en_filename
                if self.save_srt_file(english_subtitle_segments, srt_en_path):
                    output_files["srt_english"] = srt_en_path
                
                # 英文 TXT 文件（如果启用）
                if export_txt:
                    txt_en_filename = f"{video_stem}_en.txt"
                    txt_en_path = output_dir / txt_en_filename
                    if self.save_txt_file(english_subtitle_segments, txt_en_path):
                        output_files["txt_english"] = txt_en_path
        else:
            self.logger.warning("没有可用的英文内容，无法生成英文字幕文件")
        
        self.logger.info(f"已生成 {len(output_files)} 个字幕文件")
        return output_files

    def resolve_filename_conflict(self, file_path: Path) -> Path:
        """
        解决文件名冲突。如果文件已存在，则在文件名后添加序号。

        Args:
            file_path: 原始文件路径

        Returns:
            解决冲突后的文件路径
        """
        if not file_path.exists():
            return file_path

        stem = file_path.stem
        suffix = file_path.suffix
        parent = file_path.parent

        counter = 1
        while True:
            new_name = f"{stem}_{counter}{suffix}"
            new_path = parent / new_name
            if not new_path.exists():
                self.logger.debug(f"文件名冲突已解决: {file_path.name} -> {new_name}")
                return new_path
            counter += 1


if __name__ == "__main__":
    # 测试字幕生成器
    import sys
    from pathlib import Path
    import tempfile
    import json

    logging.basicConfig(level=logging.DEBUG)

    # 创建模拟的转写结果
    mock_result = {
        "segments": [
            {"start": 0.0, "end": 5.5, "text": "你好，欢迎使用 Voisrt。"},
            {"start": 5.5, "end": 10.2, "text": "这是一个本地语音识别工具。"},
            {"start": 10.2, "end": 15.8, "text": "希望你喜欢它的表现。"}
        ],
        "translation": [
            {"start": 0.0, "end": 5.5, "text": "Hello, welcome to Voisrt."},
            {"start": 5.5, "end": 10.2, "text": "This is a local speech recognition tool."},
            {"start": 10.2, "end": 15.8, "text": "Hope you like its performance."}
        ],
        "language": "zh",
        "duration": 15.8
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = Path(tmpdir)
        generator = SubtitleGenerator()

        print("测试字幕生成功能...")
        output_files = generator.generate_subtitles_from_transcription(
            transcription_result=mock_result,
            video_stem="test_video",
            output_dir=output_dir,
            output_original=True,
            export_txt=True,
            language_code="zh"
        )

        print(f"生成的文件: {output_files}")
        
        for file_type, file_path in output_files.items():
            if file_path.exists():
                print(f"\n{file_type}: {file_path.name}")
                print("-" * 40)
                try:
                    content = file_path.read_text(encoding="utf-8")
                    print(content[:200] + "..." if len(content) > 200 else content)
                except Exception as e:
                    print(f"读取文件失败: {e}")
            else:
                print(f"\n{file_type}: 文件未生成")

        # 测试文件名冲突解决
        print("\n测试文件名冲突解决...")
        test_file = output_dir / "test_video_zh.srt"
        if test_file.exists():
            resolved = generator.resolve_filename_conflict(test_file)
            print(f"冲突解决: {test_file.name} -> {resolved.name}")
        else:
            print("测试文件不存在，跳过冲突解决测试")