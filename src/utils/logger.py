import logging
import logging.handlers
import os
import sys
from pathlib import Path
from typing import Optional


def get_log_dir() -> Path:
    """
    获取日志目录路径。
    优先级：%APPDATA%\\Voisrt\\logs\\ > 用户文档目录\\Voisrt\\logs\\ > 当前目录\\logs\\ > 临时目录\\Voisrt\\logs\\
    """
    possible_locations = []
    
    # 1. APPDATA 目录（标准 Windows 应用程序数据目录）
    appdata = os.environ.get("APPDATA")
    if appdata:
        possible_locations.append(Path(appdata) / "Voisrt" / "logs")
    
    # 2. 用户文档目录
    try:
        user_docs = Path.home() / "Documents"
        possible_locations.append(user_docs / "Voisrt" / "logs")
    except Exception:
        pass  # 忽略 Path.home() 可能引发的异常
    
    # 3. 当前工作目录
    try:
        cwd = Path.cwd()
        possible_locations.append(cwd / "logs")
    except Exception:
        pass
    
    # 4. 临时目录（最后手段）
    temp_dir = Path(os.environ.get("TEMP", os.environ.get("TMP", ".")))
    possible_locations.append(temp_dir / "Voisrt" / "logs")
    
    # 尝试每个可能的位置，直到找到可写的目录
    for log_dir in possible_locations:
        try:
            # 尝试创建目录（如果不存在）
            log_dir.mkdir(parents=True, exist_ok=True)
            
            # 测试目录是否可写
            test_file = log_dir / ".write_test"
            try:
                test_file.touch(exist_ok=True)
                test_file.unlink(missing_ok=True)
                # 如果成功，返回这个目录
                return log_dir
            except (PermissionError, OSError):
                # 目录存在但不可写，继续尝试下一个
                continue
                
        except (PermissionError, OSError, FileNotFoundError):
            # 创建目录失败，继续尝试下一个
            continue
    
    # 如果所有位置都失败，抛出最后一个异常
    last_dir = possible_locations[-1]
    try:
        last_dir.mkdir(parents=True, exist_ok=True)
        return last_dir
    except Exception as e:
        raise RuntimeError(f"无法创建日志目录。尝试了以下位置: {possible_locations}") from e


def get_log_file_path() -> Path:
    """获取当前日志文件路径（按日期分割）"""
    log_dir = get_log_dir()
    return log_dir / "voisrt.log"


def setup_logger(name: str = "voisrt", level: int = logging.INFO) -> logging.Logger:
    """
    配置并返回一个日志记录器。

    Args:
        name: 日志记录器名称
        level: 日志级别，默认 INFO

    Returns:
        配置好的 logging.Logger 实例
    """
    logger = logging.getLogger(name)
    if logger.handlers:  # 避免重复配置
        return logger

    logger.setLevel(level)

    # 格式
    formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件处理器（按大小轮转，最多保留5个备份，每个10MB）
    try:
        log_file = get_log_file_path()
        file_handler = logging.handlers.RotatingFileHandler(
            log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except (PermissionError, OSError, IOError) as e:
        # 无法创建文件处理器，只使用控制台日志
        logger.warning(f"无法创建日志文件 {e}，将仅使用控制台输出")

    return logger


def get_logger(name: str = "voisrt") -> logging.Logger:
    """
    获取已配置的日志记录器（快捷方式）。
    如果尚未配置，会使用默认设置进行配置。
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        setup_logger(name)
    return logger


if __name__ == "__main__":
    # 测试日志功能
    test_logger = setup_logger()
    test_logger.info("日志模块测试开始")
    test_logger.debug("这是一条调试消息")
    test_logger.warning("这是一条警告消息")
    test_logger.error("这是一条错误消息")
    try:
        1 / 0
    except Exception as e:
        test_logger.exception("测试异常捕获")
    test_logger.info("日志模块测试结束")
    print(f"日志文件位置: {get_log_file_path()}")