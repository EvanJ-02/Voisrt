"""
轻量级国际化(i18n)模块。
提供纯离线的 UI 文本翻译功能。
"""

from src.utils.config_manager import get_config

TRANSLATIONS = {
    "zh": {
        "window_title": "SRT Maker",
        "file_list_title": "文件列表",
        "settings_title": "设置",
        "advanced_settings_title": "高级设置",
        "start_button": "开始生成",
        "processing": "处理中...",
        "clear_button": "全部清空",
        "remove_button": "移除所选",
        "browse": "浏览",
        "select_output_dir": "选择输出目录",
        "no_files": "没有待处理文件",
        "add_files_first": "请先添加文件",
        "confirm": "确认",
        "cancel": "取消",
        "confirm_clear": "确定清空列表？",
        "processing_complete": "所有任务处理完成",
        "error_occurred": "发生错误",
        "file_completed": "文件处理完成",
        "original_subtitle": "导出原语言字幕",
        "export_txt": "导出 TXT 文件",
        "auto_optimization": "自动优化",
        "manual_settings": "手动设置",
        "model_label": "模型",
        "precision_label": "精度",
        "output_dir_label": "输出目录",
        "language_label": "转写语言",
        "file_menu": "文件",
        "help_menu": "帮助",
        "about": "关于",
        "exit": "退出",
        "open_files": "添加文件",
        "remove_selected": "移除所选",
        "clear_list": "清空列表",
        "open_in_explorer": "在资源管理器中打开",
        "prompt_select_files": "请选择视频文件",
        "video_files": "视频文件",
        "all_files": "所有文件",
        "model_turbo": "Medium (正常)",
        "model_base": "base (快速)",
        "precision_recommended": "int8_float16 (推荐)",
        "precision_high": "float16 (高精度)",
        "precision_performance": "int8 (高性能)",
        "status_ready": "就绪",
        "initializing": "正在初始化...",
        "processing_start": "开始处理",
        "processing": "处理中",
        "processing_done": "完成",
        "processing_failed": "失败",
        "all_completed": "所有文件处理完成",
        "task_cancelled": "处理任务已取消",
        "output_dir_placeholder": "默认输出目录为软件安装根目录Outputs文件夹",
        "open_output_dir": "打开目录",
        "empty_list_placeholder": "拖拽文件到此处或点击添加文件",
        "hint": "提示",
        "detecting_hardware": "正在检测硬件",
        "detection_complete": "检测完毕",
        "computer_terrible": "出错咯，你电脑太垃圾",
    },
    "en": {
        "window_title": "SRT Maker",
        "file_list_title": "File List",
        "settings_title": "Settings",
        "advanced_settings_title": "Advanced Settings",
        "start_button": "Start",
        "processing": "Processing...",
        "clear_button": "Clear All",
        "remove_button": "Remove Selected",
        "browse": "Browse",
        "select_output_dir": "Select Output Directory",
        "no_files": "No pending files",
        "add_files_first": "Please add files first",
        "confirm": "Confirm",
        "cancel": "Cancel",
        "confirm_clear": "Clear the list?",
        "processing_complete": "All tasks completed",
        "error_occurred": "Error occurred",
        "file_completed": "File processing completed",
        "original_subtitle": "Export Original Subtitles",
        "export_txt": "Export TXT",
        "auto_optimization": "Auto Optimization",
        "manual_settings": "Manual Settings",
        "model_label": "Model",
        "precision_label": "Precision",
        "output_dir_label": "Output",
        "language_label": "Transcription Language",
        "file_menu": "File",
        "help_menu": "Help",
        "about": "About",
        "exit": "Exit",
        "open_files": "Add Files",
        "remove_selected": "Remove Selected",
        "clear_list": "Clear List",
        "open_in_explorer": "Open in Explorer",
        "prompt_select_files": "Please select video files",
        "video_files": "Video Files",
        "all_files": "All Files",
        "model_turbo": "Medium (Ordinary)",
        "model_base": "base (Fast)",
        "precision_recommended": "int8_float16 (Recommended)",
        "precision_high": "float16 (High Precision)",
        "precision_performance": "int8 (High Performance)",
        "status_ready": "Ready",
        "initializing": "Initializing...",
        "processing_start": "Starting",
        "processing": "Processing",
        "processing_done": "Done",
        "processing_failed": "Failed",
        "all_completed": "All tasks completed",
        "task_cancelled": "Task cancelled",
        "output_dir_placeholder": "Default output directory is 'Outputs' in the installation root",
        "open_output_dir": "Open Dir",
        "empty_list_placeholder": "Drop files here or click to add files",
        "hint": "Hint",
        "detecting_hardware": "Detecting hardware...",
        "detection_complete": "Detection complete",
        "computer_terrible": "Warning! Your computer is terrible!",
    }
}

_current_language = "zh"


def get_ui_language() -> str:
    """获取当前 UI 语言"""
    try:
        config = get_config()
        if hasattr(config, 'ui_language'):
            return config.ui_language
    except Exception:
        pass
    return _current_language


def set_ui_language(lang: str) -> None:
    """设置 UI 语言"""
    global _current_language
    if lang in TRANSLATIONS:
        _current_language = lang
        try:
            config = get_config()
            config.ui_language = lang
            config.save()
        except Exception:
            pass


def tr(key: str, lang: str = None) -> str:
    """
    根据 key 获取翻译文本。

    Args:
        key: 翻译键名

    Returns:
        翻译后的文本，如果找不到 key 则返回 key 本身
    """
    use_lang = lang or get_ui_language()
    translations = TRANSLATIONS.get(use_lang, TRANSLATIONS["zh"])
    return translations.get(key, key)
