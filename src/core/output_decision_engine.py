import logging
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Set, List
from pathlib import Path


class OutputLanguageType(str, Enum):
    """输出语言类型枚举"""
    ORIGINAL = "original"    # 原语言
    ENGLISH = "english"      # 英语
    # TARGET 已移除（不再支持目标语言翻译）


@dataclass
class OutputDecision:
    """输出决策结果"""
    output_languages: Set[OutputLanguageType]  # 需要输出的语言类型
    skip_original: bool = False  # 是否跳过原语言（例如原语言为英语时，避免与英语输出重复）
    
    def should_output_original(self) -> bool:
        """是否需要输出原语言"""
        return OutputLanguageType.ORIGINAL in self.output_languages and not self.skip_original
    
    def should_output_english(self) -> bool:
        """是否需要输出英语"""
        return OutputLanguageType.ENGLISH in self.output_languages
    
    # def should_output_target(self) -> bool:  # 已移除（不再支持目标语言翻译）
    
    def get_all_languages(self) -> List[str]:
        """获取所有需要输出的语言代码列表"""
        languages = []
        if self.should_output_original():
            languages.append("original")  # 原语言用特殊标识
        if self.should_output_english():
            languages.append("en")
        # 目标语言已移除
        return languages


class OutputDecisionEngine:
    """
    输出决策引擎，负责根据用户设置决定输出哪些语言的字幕文件。
    
    决策逻辑：
    1. 用户设置 output_original_subtitle -> 输出原语言
    2. 系统强制要求 -> 输出英语（_en.srt）
    # 3. 目标语言输出已移除（不再支持两步法翻译）
    
    特殊情况：
    - 如果原语言是英语，跳过原语言输出（避免与英语输出重复）
    """
    
    def __init__(self):
        self.logger = logging.getLogger("voisrt.output_decision")
    
    def make_decision(
        self,
        output_original_subtitle: bool,
        detected_language: Optional[str] = None
    ) -> OutputDecision:
        """
        根据用户设置做出输出决策。
        
        Args:
            output_original_subtitle: 是否输出原语言字幕
            detected_language: 检测到的原语言代码（可选），用于特殊逻辑判断
        
        Returns:
            OutputDecision 对象
        """
        output_languages = set()
        
        # 1. 原语言输出决策
        if output_original_subtitle:
            output_languages.add(OutputLanguageType.ORIGINAL)
        
        # 2. 英语输出决策（系统强制）
        # 始终输出英语字幕（_en.srt），除非原语言就是英语且没有目标语言设置
        # 这是 Voisrt 的核心特性：强制英文字幕
        output_languages.add(OutputLanguageType.ENGLISH)
        
        # 3. 目标语言输出决策（已移除）
        target_lang = None  # 保留变量以兼容现有代码，但始终为None
        
        # 特殊情况处理
        skip_original = False
        
        if detected_language:
            detected_lang = detected_language.lower()
            
            # 如果原语言是英语，跳过原语言输出（避免与英语输出重复）
            if detected_lang == "en":
                skip_original = True
                self.logger.debug("原语言为英语，跳过原语言输出")
            
            # 目标语言相关逻辑已移除（不再支持两步法翻译）
        
        decision = OutputDecision(
            output_languages=output_languages,
            skip_original=skip_original
        )
        
        self.logger.info(
            f"输出决策: 原语言={decision.should_output_original()}, "
            f"英语={decision.should_output_english()}"
            # 目标语言已移除
        )
        
        return decision
    
    def generate_output_filenames(
        self,
        video_stem: str,
        output_dir: Path,
        decision: OutputDecision,
        detected_language: Optional[str] = None,
        export_txt: bool = False
    ) -> dict:
        """
        根据输出决策生成所有可能的输出文件名。
        
        Args:
            video_stem: 视频文件主干名
            output_dir: 输出目录
            decision: 输出决策
            detected_language: 检测到的原语言代码（用于原语言文件名）
            export_txt: 是否生成 TXT 文件
        
        Returns:
            字典，键为文件类型，值为完整文件路径
            文件类型格式: {srt|txt}_{language_type}_{language_code}
            例如: srt_original_zh, txt_english_en, srt_target_fr
        """
        filenames = {}
        
        # 原语言文件
        if decision.should_output_original():
            # 如果语言检测失败，使用默认后缀 "_original"
            if detected_language:
                lang_code = detected_language.lower()
            else:
                lang_code = "original"
                self.logger.warning("语言检测失败，使用默认后缀 '_original' 作为原语言文件名")
            
            # SRT 文件
            srt_filename = f"{video_stem}_{lang_code}.srt"
            filenames[f"srt_original_{lang_code}"] = output_dir / srt_filename
            # TXT 文件
            if export_txt:
                txt_filename = f"{video_stem}_{lang_code}.txt"
                filenames[f"txt_original_{lang_code}"] = output_dir / txt_filename
        
        # 英语文件
        if decision.should_output_english():
            # SRT 文件
            srt_filename = f"{video_stem}_en.srt"
            filenames["srt_english_en"] = output_dir / srt_filename
            # TXT 文件
            if export_txt:
                txt_filename = f"{video_stem}_en.txt"
                filenames["txt_english_en"] = output_dir / txt_filename
        
        # 目标语言文件（已移除）
        
        self.logger.debug(f"生成的输出文件名: {filenames}")
        return filenames


if __name__ == "__main__":
    # 测试输出决策引擎
    import sys
    logging.basicConfig(level=logging.DEBUG)
    
    engine = OutputDecisionEngine()
    
    test_cases = [
        # (output_original, detected_lang, description)
        (True, "zh", "中文视频，输出原语言+英语"),
        (False, "zh", "中文视频，仅输出英语"),
        (True, "en", "英语视频，输出英语（跳过原语言）"),
        (False, "en", "英语视频，仅输出英语"),
        (True, "ja", "日语视频，输出原语言+英语"),
        (False, "fr", "法语视频，仅输出英语"),
    ]
    
    for output_original, detected_lang, desc in test_cases:
        print(f"\n测试: {desc}")
        print(f"  设置: 原语言={output_original}, 检测语言={detected_lang}")
        
        decision = engine.make_decision(output_original, detected_lang)
        
        print(f"  决策结果:")
        print(f"    - 输出原语言: {decision.should_output_original()}")
        print(f"    - 输出英语: {decision.should_output_english()}")
        # 目标语言已移除
        
        # 生成文件名
        filenames = engine.generate_output_filenames(
            video_stem="test_video",
            output_dir=Path("."),
            decision=decision,
            detected_language=detected_lang,
            export_txt=True
        )
        
        print(f"  生成的文件名:")
        for file_type, path in filenames.items():
            print(f"    - {file_type}: {path.name}")