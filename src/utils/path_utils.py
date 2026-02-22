"""
路径工具模块，提供跨开发环境和打包环境的路径处理功能。
"""
import sys
import os
from pathlib import Path


def get_app_root() -> Path:
    """
    获取应用程序根目录路径。
    
    在开发环境中，返回项目根目录。
    在 PyInstaller 打包环境中（sys.frozen = True），返回可执行文件所在目录。
    
    Returns:
        Path: 应用程序根目录路径
    """
    # 检查是否在 PyInstaller 打包环境中
    if getattr(sys, 'frozen', False):
        # 打包环境：返回可执行文件所在目录
        # sys.executable 是可执行文件的路径（如 Voisrt.exe）
        app_root = Path(sys.executable).parent
    else:
        # 开发环境：返回项目根目录（src 目录的父目录）
        # 假设此文件位于 src/utils/path_utils.py
        app_root = Path(__file__).parent.parent.parent
    
    return app_root.resolve()


def get_resource_path(relative_path: str) -> Path:
    """
    获取资源文件的绝对路径。
    
    Args:
        relative_path: 相对于应用程序根目录的资源路径
        
    Returns:
        Path: 资源文件的绝对路径
    """
    app_root = get_app_root()
    resource_path = app_root / relative_path
    
    # 确保路径存在（对于文件，检查父目录；对于目录，检查目录本身）
    if resource_path.suffix:  # 有后缀，可能是文件
        resource_path.parent.mkdir(parents=True, exist_ok=True)
    else:  # 无后缀，可能是目录
        resource_path.mkdir(parents=True, exist_ok=True)
    
    return resource_path


def get_models_dir() -> Path:
    """
    获取模型目录路径。

    Returns:
        Path: 模型目录路径
    """
    # 1. 首先检查打包环境的内部资源目录
    if getattr(sys, 'frozen', False):
        resource_root = get_resource_root()
        meipass_models = resource_root / "models"
        if meipass_models.is_dir():
            return meipass_models
    
    # 2. 检查 _internal/models（单目录打包模式）
    app_root = get_app_root()
    internal_models = app_root / "_internal" / "models"
    if internal_models.is_dir():
        return internal_models
    
    # 3. 检查 app_root/models（开发环境或旧版打包）
    app_models = app_root / "models"
    if app_models.is_dir():
        return app_models
    
    # 4. 如果都不存在，返回默认路径（将尝试创建）
    return get_resource_path("models")


def get_ffmpeg_path() -> Path:
    """
    获取 FFmpeg 可执行文件路径。
    
    Returns:
        Path: FFmpeg 可执行文件路径
    """
    ffmpeg_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    
    # 1. 检查打包环境的内部资源目录
    if getattr(sys, 'frozen', False):
        resource_root = get_resource_root()
        meipass_ffmpeg = resource_root / ffmpeg_name
        if meipass_ffmpeg.is_file():
            return meipass_ffmpeg
    
    # 2. 检查 _internal 目录（单目录打包模式）
    app_root = get_app_root()
    internal_ffmpeg = app_root / "_internal" / ffmpeg_name
    if internal_ffmpeg.is_file():
        return internal_ffmpeg
    
    # 3. 检查 app_root 目录（开发环境或旧版打包）
    app_ffmpeg = app_root / ffmpeg_name
    if app_ffmpeg.is_file():
        return app_ffmpeg
    
    # 4. 如果都不存在，返回默认路径（将尝试创建）
    return get_resource_path(ffmpeg_name)


def get_ffprobe_path() -> Path:
    """
    获取 FFprobe 可执行文件路径。
    
    Returns:
        Path: FFprobe 可执行文件路径
    """
    ffprobe_name = "ffprobe.exe" if sys.platform == "win32" else "ffprobe"
    
    # 1. 检查打包环境的内部资源目录
    if getattr(sys, 'frozen', False):
        resource_root = get_resource_root()
        meipass_ffprobe = resource_root / ffprobe_name
        if meipass_ffprobe.is_file():
            return meipass_ffprobe
    
    # 2. 检查 _internal 目录（单目录打包模式）
    app_root = get_app_root()
    internal_ffprobe = app_root / "_internal" / ffprobe_name
    if internal_ffprobe.is_file():
        return internal_ffprobe
    
    # 3. 检查 app_root 目录（开发环境或旧版打包）
    app_ffprobe = app_root / ffprobe_name
    if app_ffprobe.is_file():
        return app_ffprobe
    
    # 4. 如果都不存在，返回默认路径（将尝试创建）
    return get_resource_path(ffprobe_name)


def get_resource_root() -> Path:
    """
    获取内部资源目录路径。
    
    在 PyInstaller 打包环境中：
    - 单文件模式 (_MEIPASS): 返回 sys._MEIPASS
    - 单目录模式 (onedir): 返回 sys.executable 所在目录或 _internal 目录
    
    在开发环境中，返回项目根目录（src 目录的父目录）。
    
    Returns:
        Path: 内部资源目录路径
    """
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包环境
        if hasattr(sys, '_MEIPASS'):
            # 单文件模式
            return Path(sys._MEIPASS)
        else:
            # 单目录模式
            # 资源可能在 _internal 目录或根目录
            app_path = Path(sys.executable).parent
            internal_path = app_path / "_internal"
            if internal_path.exists():
                return internal_path
            return app_path
    else:
        # 开发环境：返回项目根目录
        return Path(__file__).parent.parent.parent


def ensure_dir_exists(path: Path) -> Path:
    """
    确保目录存在，如果不存在则创建。
    
    Args:
        path: 目录路径
        
    Returns:
        Path: 确保存在的目录路径
    """
    path.mkdir(parents=True, exist_ok=True)
    return path