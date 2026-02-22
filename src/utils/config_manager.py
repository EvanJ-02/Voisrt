import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Union


class ConfigManager:
    """
    配置管理器，支持 JSON 文件存储。

    配置项包括：
    - model_selection: 'medium' 或 'base'
    - compute_precision: 'int8', 'float16', 'int8_float16'
    - language: 'auto' 或语言代码
    - output_path: 自定义输出目录（为空则使用默认逻辑）
    - dark_mode: 是否启用深色主题
    - window_geometry: 窗口位置和大小
    """

    DEFAULT_CONFIG = {
        "model_selection": "medium",
        "compute_precision": "int8_float16",
        "language": "auto",
        "output_path": "",
        "dark_mode": False,
        "window_geometry": None,
        "ffmpeg_path": "",
        "ffprobe_path": "",
        "auto_optimization": True,
        "ui_language": "en",
    }

    def __init__(self, config_path: Optional[Union[str, Path]] = None):
        """
        初始化配置管理器。

        Args:
            config_path: 配置文件路径。如果为 None，则使用默认路径。
        """
        if config_path is None:
            # 默认配置路径：%APPDATA%\\Voisrt\\config.json
            appdata = os.environ.get("APPDATA")
            if appdata:
                config_dir = Path(appdata) / "Voisrt"
            else:
                # 回退到用户文档目录
                config_dir = Path.home() / "Documents" / "Voisrt"
            try:
                config_dir.mkdir(parents=True, exist_ok=True)
            except (PermissionError, OSError):
                # 如果默认目录无权限，回退到用户主目录下的 .voisrt 目录
                config_dir = Path.home() / ".voisrt"
                config_dir.mkdir(parents=True, exist_ok=True)
            self.config_path = config_dir / "config.json"
        else:
            self.config_path = Path(config_path)

        self._config: Dict[str, Any] = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """从文件加载配置，如果文件不存在则返回默认配置"""
        if not self.config_path.is_file():
            return self.DEFAULT_CONFIG.copy()

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
        except (json.JSONDecodeError, OSError):
            # 文件损坏或读取失败，返回默认配置
            return self.DEFAULT_CONFIG.copy()

        # 合并加载的配置与默认配置，确保所有键都存在
        config = self.DEFAULT_CONFIG.copy()
        config.update(loaded)
        return config

    def save(self) -> None:
        """保存配置到文件"""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
        except (PermissionError, OSError) as e:
            # 如果无法保存配置，记录警告但继续运行
            import logging
            logging.warning(f"无法保存配置文件到 {self.config_path}: {e}")

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值。

        Args:
            key: 配置键
            default: 如果键不存在时返回的默认值

        Returns:
            配置值
        """
        return self._config.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """
        设置配置值。

        Args:
            key: 配置键
            value: 配置值
        """
        self._config[key] = value

    def delete(self, key: str) -> None:
        """
        删除配置键。

        Args:
            key: 要删除的键
        """
        if key in self._config:
            del self._config[key]

    def reset(self) -> None:
        """重置配置为默认值"""
        self._config = self.DEFAULT_CONFIG.copy()

    @property
    def model_selection(self) -> str:
        """获取模型选择"""
        return self.get("model_selection", "medium")

    @model_selection.setter
    def model_selection(self, value: str) -> None:
        """设置模型选择"""
        self.set("model_selection", value)

    @property
    def compute_precision(self) -> str:
        """获取计算精度"""
        return self.get("compute_precision", "int8_float16")

    @compute_precision.setter
    def compute_precision(self, value: str) -> None:
        """设置计算精度"""
        self.set("compute_precision", value)

    @property
    def language(self) -> str:
        """获取语言设置"""
        return self.get("language", "auto")

    @language.setter
    def language(self, value: str) -> None:
        """设置语言设置"""
        self.set("language", value)

    @property
    def output_path(self) -> str:
        """获取输出路径（空字符串表示使用默认逻辑）"""
        return self.get("output_path", "")

    @output_path.setter
    def output_path(self, value: str) -> None:
        """设置输出路径"""
        self.set("output_path", value)

    @property
    def dark_mode(self) -> bool:
        """获取深色模式设置"""
        return self.get("dark_mode", False)

    @dark_mode.setter
    def dark_mode(self, value: bool) -> None:
        """设置深色模式"""
        self.set("dark_mode", value)

    @property
    def window_geometry(self) -> Optional[Dict[str, int]]:
        """获取窗口几何信息"""
        return self.get("window_geometry")

    @window_geometry.setter
    def window_geometry(self, value: Optional[Dict[str, int]]) -> None:
        """设置窗口几何信息"""
        self.set("window_geometry", value)

    @property
    def ffmpeg_path(self) -> str:
        """获取 FFmpeg 路径"""
        return self.get("ffmpeg_path", "")

    @ffmpeg_path.setter
    def ffmpeg_path(self, value: str) -> None:
        """设置 FFmpeg 路径"""
        self.set("ffmpeg_path", value)

    @property
    def ffprobe_path(self) -> str:
        """获取 FFprobe 路径"""
        return self.get("ffprobe_path", "")

    @ffprobe_path.setter
    def ffprobe_path(self, value: str) -> None:
        """设置 FFprobe 路径"""
        self.set("ffprobe_path", value)

    @property
    def output_original(self) -> bool:
        """是否输出原语言字幕"""
        return self.get("output_original", True)

    @output_original.setter
    def output_original(self, value: bool) -> None:
        """设置是否输出原语言字幕"""
        self.set("output_original", value)

    @property
    def export_txt(self) -> bool:
        """是否导出TXT纯文本"""
        return self.get("export_txt", False)

    @export_txt.setter
    def export_txt(self, value: bool) -> None:
        """设置是否导出TXT纯文本"""
        self.set("export_txt", value)

    @property
    def auto_optimization(self) -> bool:
        """是否启用自动优化"""
        return self.get("auto_optimization", True)

    @auto_optimization.setter
    def auto_optimization(self, value: bool) -> None:
        """设置是否启用自动优化"""
        self.set("auto_optimization", value)

    @property
    def ui_language(self) -> str:
        """获取 UI 语言设置"""
        return self.get("ui_language", "zh")

    @ui_language.setter
    def ui_language(self, value: str) -> None:
        """设置 UI 语言"""
        self.set("ui_language", value)


# 全局配置实例
_config_instance: Optional[ConfigManager] = None


def get_config() -> ConfigManager:
    """
    获取全局配置管理器实例（单例模式）。
    """
    global _config_instance
    if _config_instance is None:
        _config_instance = ConfigManager()
    return _config_instance


if __name__ == "__main__":
    # 测试配置管理器
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        config_file = Path(tmpdir) / "test_config.json"
        config = ConfigManager(config_file)

        print("初始配置:")
        print(f"  模型选择: {config.model_selection}")
        print(f"  输出路径: {config.output_path}")

        # 修改配置
        config.model_selection = "base"
        config.output_path = "C:\\Custom\\Output"
        config.dark_mode = True
        config.save()

        # 重新加载
        config2 = ConfigManager(config_file)
        print("重新加载后:")
        print(f"  模型选择: {config2.model_selection}")
        print(f"  输出路径: {config2.output_path}")
        print(f"  深色模式: {config2.dark_mode}")

        # 测试全局实例
        global_config = get_config()
        print(f"全局实例输出路径: {global_config.output_path}")
