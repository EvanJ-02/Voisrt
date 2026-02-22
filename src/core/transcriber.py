import logging
import gc
import platform
from pathlib import Path
from typing import Optional, List, Tuple, Dict, Any, Callable
import time

from .models import ModelType, ComputePrecision
from ..utils.hash_utils import verify_model_directory
from ..utils import path_utils


class Transcriber:
    """
    faster-whisper 转写器封装，负责模型加载、音频转写与翻译。
    """

    def __init__(self, models_root: Optional[Path] = None):
        """
        初始化转写器。

        Args:
            models_root: 模型根目录路径。如果为 None，则使用项目根目录下的 'models/' 目录。
        """
        if models_root is None:
            self.models_root = path_utils.get_models_dir()
        else:
            self.models_root = Path(models_root)

        self.logger = logging.getLogger("voisrt.transcriber")
        self._model_cache: Dict[str, Any] = {}  # 模型路径 -> 模型实例

    def get_model_path(self, model_type: ModelType) -> Path:
        """
        根据模型类型获取模型目录路径。
        优先使用转换后的模型目录（带 -ct2 后缀），如果不存在则使用原始目录。

        Args:
            model_type: 模型类型（MEDIUM 或 BASE）

        Returns:
            模型目录路径

        Raises:
            FileNotFoundError: 模型目录不存在
        """
        base_names = {
            ModelType.MEDIUM: "whisper-medium",
            ModelType.BASE: "whisper-base",
        }
        base_name = base_names[model_type]
        
        ct2_dir = self.models_root / f"{base_name}-ct2"
        if ct2_dir.is_dir():
            self.logger.debug(f"使用转换后的模型目录: {ct2_dir}")
            return ct2_dir
        
        original_dir = self.models_root / base_name
        if original_dir.is_dir():
            self.logger.debug(f"使用原始模型目录: {original_dir}")
            return original_dir
        
        raise FileNotFoundError(f"模型目录不存在: {original_dir} (也未找到转换后的目录 {ct2_dir})")

    def verify_model_integrity(self, model_type: ModelType) -> Dict[str, bool]:
        """
        验证模型文件的完整性（通过哈希校验）。
        对于转换后的模型目录（-ct2），跳过完整性验证（假设转换过程已保证完整性）。

        Args:
            model_type: 模型类型

        Returns:
            字典，键为文件相对路径，值为验证结果（True/False）
        """
        model_dir = self.get_model_path(model_type)
        self.logger.info(f"正在验证模型完整性: {model_dir.name}")

        # 如果使用转换后的目录，跳过完整性验证（假设转换过程已保证完整性）
        if "-ct2" in model_dir.name:
            self.logger.info("转换后的模型目录，跳过完整性验证")
            return {}

        results = verify_model_directory(model_dir)
        
        if not results:
            self.logger.warning("未找到哈希清单文件，跳过完整性验证")
            return {}

        # 统计验证结果
        total = len(results)
        passed = sum(1 for valid in results.values() if valid)
        failed = total - passed

        if failed == 0:
            self.logger.info(f"模型完整性验证通过 ({passed}/{total} 个文件)")
        else:
            self.logger.warning(f"模型完整性验证失败: {failed}/{total} 个文件不匹配")
            for file_path, valid in results.items():
                if not valid:
                    self.logger.warning(f"  文件验证失败: {file_path}")

        return results

    def load_model(
        self,
        model_type: ModelType,
        compute_precision: ComputePrecision = ComputePrecision.INT8_FLOAT16,
        device: str = "cpu",
        num_workers: int = 1,
        skip_verification: bool = False
    ) -> Any:
        """
        加载 faster-whisper 模型。

        Args:
            model_type: 模型类型
            compute_precision: 计算精度
            device: 设备类型 ('cpu' 或 'cuda')
            num_workers: 工作线程数
            skip_verification: 是否跳过模型完整性验证（True 表示跳过，False 表示验证）

        Returns:
            faster_whisper.WhisperModel 实例

        Raises:
            ImportError: faster-whisper 未安装
            RuntimeError: 模型加载失败
        """
        model_dir = self.get_model_path(model_type)
        
        if not skip_verification:
            integrity_results = self.verify_model_integrity(model_type)
            if integrity_results:
                failed_files = [f for f, valid in integrity_results.items() if not valid]
                if failed_files:
                    self.logger.error(f"模型完整性校验失败: {len(failed_files)} 个文件不匹配")
                    self.logger.warning("将继续加载模型，但可能产生不可预期的结果")
        else:
            self.logger.debug("跳过模型完整性验证")
        
        # 根据设备类型调整计算精度（CPU 不支持 int8_float16）
        adjusted_precision = compute_precision
        if device == "cpu":
            if compute_precision == ComputePrecision.INT8_FLOAT16:
                adjusted_precision = ComputePrecision.INT8
                self.logger.info("CPU 设备不支持 int8_float16，自动调整为 int8")
            elif compute_precision == ComputePrecision.FLOAT16:
                adjusted_precision = ComputePrecision.INT8
                self.logger.info("CPU 设备上 float16 可能效率较低，自动调整为 int8")
        
        cache_key = f"{model_type}_{adjusted_precision}_{device}"

        # 检查缓存
        if cache_key in self._model_cache:
            self.logger.debug(f"使用缓存的模型: {cache_key}")
            return self._model_cache[cache_key]

        try:
            import faster_whisper
        except ImportError as e:
            self.logger.error("faster-whisper 未安装")
            raise ImportError("请安装 faster-whisper: pip install faster-whisper") from e

        self.logger.info(f"正在加载模型: {model_dir.name}，精度: {adjusted_precision}，设备: {device}")

        try:
            precision_map = {
                ComputePrecision.INT8: "int8",
                ComputePrecision.FLOAT16: "float16",
                ComputePrecision.INT8_FLOAT16: "int8_float16",
            }
            precision_str = precision_map[adjusted_precision]

            model = faster_whisper.WhisperModel(
                model_size_or_path=str(model_dir),
                device=device,
                compute_type=precision_str,
                num_workers=num_workers,
                download_root=None,
            )

            self._model_cache[cache_key] = model
            self.logger.info("模型加载成功")
            return model

        except Exception as e:
            self.logger.error(f"模型加载失败: {e}")
            raise RuntimeError(f"无法加载模型 {model_type}: {e}") from e

            self._model_cache[cache_key] = model
            self.logger.info("模型加载成功")
            return model

        except Exception as e:
            self.logger.error(f"模型加载失败: {e}")
            raise RuntimeError(f"无法加载模型 {model_type}: {e}") from e

    def transcribe_audio(
        self,
        audio_path: Path,
        model_type: ModelType = ModelType.MEDIUM,
        compute_precision: ComputePrecision = ComputePrecision.INT8_FLOAT16,
        language: str = "auto",
        translate_to_english: bool = True,
        vad_filter: bool = True,
        skip_verification: bool = False,
        progress_callback: Optional[Callable[[float], None]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        转写音频文件。

        Args:
            audio_path: 音频文件路径
            model_type: 模型类型
            compute_precision: 计算精度
            language: 语言代码 ('auto' 表示自动检测)
            translate_to_english: 是否翻译为英文
            vad_filter: 是否启用 VAD 过滤
            skip_verification: 是否跳过模型完整性验证
            progress_callback: 进度回调函数，接收 0.0-1.0 的浮点数
            **kwargs: 传递给 faster-whisper 的其他参数

        Returns:
            包含转写结果的字典，结构：
            {
                "segments": List[dict],  # faster-whisper 原始分段
                "language": str,         # 检测到的语言
                "duration": float,       # 音频时长（秒）
                "translation": List[dict] | None  # 翻译结果（如果 translate_to_english=True）
            }
        """
        self.logger.info(f"开始转写音频: {audio_path.name}")
        start_time = time.time()

        device = "cpu"
        try:
            import ctranslate2
            if int(ctranslate2.get_cuda_device_count()) > 0:
                device = "cuda"
        except Exception:
            device = "cpu"

        if device == "cuda" and platform.system() == "Windows":
            try:
                import ctypes
                ctypes.WinDLL("cublas64_12.dll")
            except Exception:
                device = "cpu"

        model = self.load_model(
            model_type,
            compute_precision,
            device=device,
            skip_verification=skip_verification
        )
        
        # 准备转写参数
        whisper_kwargs = {
            "vad_filter": vad_filter,
            "language": None if language == "auto" else language,
            "task": "transcribe",  # 始终先获取原语言文本
        }
        whisper_kwargs.update(kwargs)

        try:
            self.logger.debug(f"转写参数: {whisper_kwargs}")
            try:
                segments, info = model.transcribe(str(audio_path), **whisper_kwargs)
            except RuntimeError as e:
                if device == "cuda" and platform.system() == "Windows":
                    msg = str(e).lower()
                    if "cublas" in msg or "cudnn" in msg:
                        self.logger.warning(f"CUDA运行库不可用，回退到CPU: {e}")
                        device = "cpu"
                        model = self.load_model(
                            model_type,
                            compute_precision,
                            device="cpu",
                            skip_verification=skip_verification
                        )
                        segments, info = model.transcribe(str(audio_path), **whisper_kwargs)
                    else:
                        raise
                else:
                    raise

            # 收集分段
            segments_list = []
            for segment in segments:
                segments_list.append({
                    "start": segment.start,
                    "end": segment.end,
                    "text": segment.text.strip(),
                    "words": getattr(segment, "words", None),
                })
                
                # 更新进度
                if progress_callback and info.duration > 0:
                    # 如果需要翻译，转写阶段只占 50% 的进度（0.0 - 0.5）
                    # 否则占 100% (0.0 - 1.0)
                    progress_scale = 0.5 if translate_to_english else 1.0
                    progress = (segment.end / info.duration) * progress_scale
                    progress = min(max(progress, 0.0), 1.0)
                    progress_callback(progress)

            result = {
                "segments": segments_list,
                "language": info.language,
                "language_probability": info.language_probability,
                "duration": info.duration,
            }

            # 如果需要翻译为英文（强制英文字幕）
            if translate_to_english:
                # 如果原语言已经是英语，不需要翻译
                if info.language == "en":
                    self.logger.info("原语言为英语，不需要翻译")
                    result["translation"] = None
                    # 补齐进度到 100%
                    if progress_callback:
                        progress_callback(1.0)
                else:
                    self.logger.info(f"翻译为英文 (原语言: {info.language})")
                    translate_kwargs = whisper_kwargs.copy()
                    translate_kwargs["task"] = "translate"
                    translate_kwargs["language"] = info.language

                    translation_model = model
                    
                    translated_segments, _ = translation_model.transcribe(str(audio_path), **translate_kwargs)
                    
                    translation_list = []
                    for segment in translated_segments:
                        translation_list.append({
                            "start": segment.start,
                            "end": segment.end,
                            "text": segment.text.strip(),
                        })
                        
                        # 更新进度 (0.5 - 1.0)
                        if progress_callback and info.duration > 0:
                            progress = 0.5 + (segment.end / info.duration) * 0.5
                            progress = min(max(progress, 0.0), 1.0)
                            progress_callback(progress)
                            
                    result["translation"] = translation_list
            else:
                result["translation"] = None

            elapsed = time.time() - start_time
            self.logger.info(f"转写完成: {len(segments_list)} 个分段，语言: {info.language}，耗时: {elapsed:.2f} 秒")

            return result

        except Exception as e:
            self.logger.error(f"转写失败: {e}")
            raise

    def cleanup(self):
        """清理模型缓存（如果有需要释放的资源）"""
        self._model_cache.clear()
        gc.collect()
        self.logger.debug("已清理模型缓存并触发垃圾回收")


if __name__ == "__main__":
    # 测试转写器
    import sys
    from pathlib import Path

    logging.basicConfig(level=logging.DEBUG)

    if len(sys.argv) < 2:
        print("用法: python transcriber.py <音频文件路径> [模型类型(medium|base)]")
        sys.exit(1)

    audio_path = Path(sys.argv[1])
    if not audio_path.is_file():
        print(f"文件不存在: {audio_path}")
        sys.exit(1)

    model_type = ModelType.MEDIUM
    if len(sys.argv) >= 3:
        try:
            model_type = ModelType(sys.argv[2].lower())
        except ValueError:
            print(f"不支持的模型类型: {sys.argv[2]}，使用默认值: medium")
            model_type = ModelType.MEDIUM

    transcriber = Transcriber()
    try:
        # 验证模型完整性
        integrity = transcriber.verify_model_integrity(model_type)
        print(f"模型完整性验证结果: {integrity}")

        # 转写测试
        result = transcriber.transcribe_audio(
            audio_path,
            model_type=model_type,
            language="auto",
            translate_to_english=True
        )

        print(f"\n检测到的语言: {result['language']} (概率: {result.get('language_probability', 0):.2%})")
        print(f"音频时长: {result['duration']:.2f} 秒")
        print(f"分段数量: {len(result['segments'])}")

        print("\n前3个分段:")
        for i, segment in enumerate(result['segments'][:3]):
            print(f"  [{segment['start']:.2f} -> {segment['end']:.2f}] {segment['text']}")

        if result['translation']:
            print(f"\n英文翻译（前3个分段）:")
            for i, trans in enumerate(result['translation'][:3]):
                print(f"  [{trans['start']:.2f} -> {trans['end']:.2f}] {trans['text']}")

    except Exception as e:
        print(f"测试失败: {e}")
        sys.exit(1)
