#!/usr/bin/env python3
"""
Voisrt - 本地智能字幕生成工具
主入口文件
"""

import time
import sys
import os
import shutil
from pathlib import Path


def _get_process_age_seconds():
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        GetCurrentProcess = kernel32.GetCurrentProcess
        GetCurrentProcess.restype = wintypes.HANDLE

        GetProcessTimes = kernel32.GetProcessTimes
        GetProcessTimes.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME),
        ]
        GetProcessTimes.restype = wintypes.BOOL

        creation = wintypes.FILETIME()
        exit_time = wintypes.FILETIME()
        kernel_time = wintypes.FILETIME()
        user_time = wintypes.FILETIME()
        ok = GetProcessTimes(
            GetCurrentProcess(),
            ctypes.byref(creation),
            ctypes.byref(exit_time),
            ctypes.byref(kernel_time),
            ctypes.byref(user_time),
        )
        if not ok:
            return None

        creation_100ns = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
        creation_unix_s = creation_100ns / 10_000_000 - 11_644_473_600
        return max(0.0, time.time() - creation_unix_s)
    except Exception:
        return None


_BOOT_T0 = time.perf_counter()
_PROC_AGE_S = _get_process_age_seconds()


def _startup_stamp(label: str) -> None:
    elapsed_s = time.perf_counter() - _BOOT_T0
    print(f"[+{elapsed_s:8.3f}s] {label}", flush=True)


if _PROC_AGE_S is None:
    _startup_stamp("main.py 开始执行 (process_age=unknown)")
else:
    _startup_stamp(f"main.py 开始执行 (process_age={_PROC_AGE_S:.3f}s)")

# 1. 优先设置 Qt 插件路径（在导入 PySide6 之前）
if getattr(sys, 'frozen', False):
    # PyInstaller 打包环境
    base_path = Path(sys._MEIPASS)
    
    # 强制指定 Qt 插件目录（双重环境变量保险）
    plugin_path = base_path / "PySide6" / "plugins"
    os.environ["QT_PLUGIN_PATH"] = str(plugin_path)
    os.environ["QT_QPA_PLUGIN_PATH"] = str(plugin_path)
    _startup_stamp(f"已设置 Qt 插件路径: {plugin_path}")
    
    # 简易调试打印（此时 logger 可能尚未初始化）
    if not plugin_path.exists():
        print(f"CRITICAL WARNING: Qt plugins not found at {plugin_path}")

# 添加项目根目录到 Python 路径，确保模块导入正常
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
_startup_stamp(f"已设置 sys.path[0]: {project_root}")

from src.utils.logger import setup_logger, get_logger
from src.utils.config_manager import get_config
from src.utils import path_utils
from src.utils.i18n import set_ui_language


def initialize() -> bool:
    """
    初始化应用程序环境。

    Returns:
        bool: 初始化是否成功
    """
    _startup_stamp("initialize() 开始")
    logger = get_logger("voisrt.main")
    logger.info("=" * 60)
    logger.info("Voisrt 启动中...")
    logger.info("=" * 60)

    # Qt 插件路径日志（在 logger 初始化后）
    if getattr(sys, 'frozen', False):
        plugin_path = Path(sys._MEIPASS) / "PySide6" / "plugins"
        if not plugin_path.exists():
            logger.warning(f"Qt plugins not found: {plugin_path}")
        else:
            logger.info(f"Qt plugins injected: {plugin_path}")

    # 检查关键依赖（faster-whisper 延迟到硬件检测完成后导入）
    try:
        _startup_stamp("准备导入 PySide6")
        import PySide6
        _startup_stamp("已导入 PySide6")
        logger.info(f"PySide6 版本: {PySide6.__version__}")
    except ImportError as e:
        logger.error(f"无法导入 PySide6: {e}")
        return False

    # 检查模型目录
    _startup_stamp("准备检查模型目录")
    models_dir = path_utils.get_models_dir()
    if not models_dir.is_dir():
        logger.error(f"模型目录不存在: {models_dir}")
        logger.error("请确保 models/ 目录包含 whisper-base 和 whisper-medium 子目录")
        return False

    # 检查 FFmpeg（优先使用系统PATH中的版本）
    _startup_stamp("准备检查 FFmpeg/FFprobe")
    ffmpeg_exe = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    ffprobe_exe = "ffprobe.exe" if sys.platform == "win32" else "ffprobe"
    
    ffmpeg_path = None
    ffprobe_path = None
    
    # 1. 检查系统PATH
    system_ffmpeg = shutil.which("ffmpeg")
    system_ffprobe = shutil.which("ffprobe")
    
    if system_ffmpeg:
        ffmpeg_path = Path(system_ffmpeg)
        # 判断是否为打包环境下的临时目录或内部目录
        if "_MEI" in str(ffmpeg_path) or "_internal" in str(ffmpeg_path) or "Voisrt" in str(ffmpeg_path):
             logger.info(f"从程序内部环境找到 ffmpeg: {ffmpeg_path}")
        else:
             logger.info(f"从系统PATH找到 ffmpeg: {ffmpeg_path}")
    else:
        # 2. 检查项目根目录
        local_ffmpeg = path_utils.get_app_root() / ffmpeg_exe
        if local_ffmpeg.is_file():
            ffmpeg_path = local_ffmpeg
            logger.info(f"从项目目录找到 ffmpeg: {ffmpeg_path}")
        else:
            logger.warning(f"未找到 ffmpeg 可执行文件（检查系统PATH和项目根目录）")
    
    if system_ffprobe:
        ffprobe_path = Path(system_ffprobe)
        if "_MEI" in str(ffprobe_path) or "_internal" in str(ffprobe_path) or "Voisrt" in str(ffprobe_path):
             logger.info(f"从程序内部环境找到 ffprobe: {ffprobe_path}")
        else:
             logger.info(f"从系统PATH找到 ffprobe: {ffprobe_path}")
    else:
        # 2. 检查项目根目录
        local_ffprobe = path_utils.get_app_root() / ffprobe_exe
        if local_ffprobe.is_file():
            ffprobe_path = local_ffprobe
            logger.info(f"从项目目录找到 ffprobe: {ffprobe_path}")
        else:
            logger.warning(f"未找到 ffprobe 可执行文件（检查系统PATH和项目根目录）")
    
    # 记录最终结果并保存到配置
    config = get_config()
    if ffmpeg_path:
        logger.info(f"将使用 ffmpeg: {ffmpeg_path}")
        config.ffmpeg_path = str(ffmpeg_path)
    if ffprobe_path:
        logger.info(f"将使用 ffprobe: {ffprobe_path}")
        config.ffprobe_path = str(ffprobe_path)
    
    # 保存配置到磁盘，确保后续组件可以读取 FFmpeg 路径
    _startup_stamp("准备保存配置")
    config.save()
    _startup_stamp("已保存配置")
    logger.info("FFmpeg 路径已保存到配置文件")
    
    # 加载配置
    logger.info(f"当前配置 - 模型: {config.model_selection}, 语言: {config.language}")
    if config.output_path:
        logger.info(f"自定义输出路径: {config.output_path}")
    else:
        logger.info("输出路径: 使用默认逻辑")

    logger.info("环境初始化完成")
    _startup_stamp("initialize() 完成")
    return True


def main():
    """
    主函数。
    """
    _startup_stamp("main() 开始")
    if not initialize():
        print("初始化失败，请检查日志文件。")
        sys.exit(1)

    logger = get_logger("voisrt.main")
    logger.info("准备启动 GUI...")
    _startup_stamp("initialize() 成功，准备启动 GUI")

    set_ui_language("en")

    # 检查是否安装了 GUI 主题库
    try:
        _startup_stamp("准备导入 qdarktheme")
        import qdarktheme
        _startup_stamp("已导入 qdarktheme")
        logger.info("qdarktheme 可用，将支持主题切换")
    except ImportError:
        _startup_stamp("qdarktheme 不可用")
        logger.warning("qdarktheme 不可用，将使用 PySide6 默认主题")

    # 启动 GUI
    _startup_stamp("准备导入 Qt Widgets/Core/Gui")
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    _startup_stamp("已导入 Qt Widgets/Core/Gui")
    
    if os.environ.get("VOISRT_DPI_POLICY", "1") != "0":
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )

    _startup_stamp("准备导入 ModernMainWindow")
    from src.gui.modern_main_window import ModernMainWindow
    _startup_stamp("已导入 ModernMainWindow")
    
    _startup_stamp("准备创建 QApplication")
    app = QApplication(sys.argv)
    _startup_stamp("QApplication 已创建")
    app.setApplicationName("Voisrt")
    app.setOrganizationName("Voisrt")
    
    # 加载现代主题样式
    try:
        _startup_stamp("准备加载 QSS")
        root_dir = path_utils.get_resource_root()
        qss_path = root_dir / "src" / "gui" / "styles" / "modern_theme.qss"
        
        if qss_path.exists():
            with open(qss_path, "r", encoding="utf-8") as f:
                app.setStyleSheet(f.read())
            logger.info(f"已加载现代主题样式: {qss_path}")
        else:
            # 尝试在开发环境中查找（如果是打包后的路径结构差异）
            dev_qss_path = Path(__file__).parent / "gui" / "styles" / "modern_theme.qss"
            if dev_qss_path.exists():
                with open(dev_qss_path, "r", encoding="utf-8") as f:
                    app.setStyleSheet(f.read())
                logger.info(f"已加载现代主题样式 (开发路径): {dev_qss_path}")
            else:
                logger.warning(f"样式文件不存在: {qss_path}")
    except Exception as e:
        logger.warning(f"加载样式文件失败: {e}")
    finally:
        _startup_stamp("QSS 加载流程结束")
    
    # 创建主窗口 (现代风格)
    _startup_stamp("准备创建主窗口")
    window = ModernMainWindow()
    _startup_stamp("主窗口已创建")
    window.show()
    _startup_stamp("主窗口已 show()")

    # 硬件检测弹窗
    from src.gui.dialogs.hardware_detect_dialog import HardwareDetectDialog

    detect_dialog = HardwareDetectDialog(window)
    detect_dialog.detection_completed.connect(window.load_settings)
    detect_dialog.show_with_animation()

    window.load_settings()

    logger.info("GUI 启动完成，进入事件循环")
    _startup_stamp("准备进入事件循环")
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
