"""
PetGuard AI - 日志工具模块

提供统一的日志配置，支持控制台输出和文件记录。
"""

import logging
import os
import sys

from config import LOG_LEVEL, LOG_FILE


def setup_logger(
    name: str = "petguard",
    level: str | None = None,
    log_file: str | None = None,
) -> logging.Logger:
    """
    初始化并返回一个配置好的 Logger 实例。

    该 Logger 同时输出到控制台（stdout）和日志文件，
    使用统一的格式便于排查问题。

    Args:
        name: Logger 名称，默认为 "petguard"。
        level: 日志级别，默认从配置中读取。
        log_file: 日志文件路径，默认从配置中读取。

    Returns:
        logging.Logger: 配置完成的 Logger 实例。

    Example:
        >>> logger = setup_logger()
        >>> logger.info("系统启动")
    """
    _level = level or LOG_LEVEL
    _log_file = log_file or LOG_FILE

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, _level.upper(), logging.INFO))

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    # 日志格式
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 文件处理器 —— 确保日志目录存在
    log_dir = os.path.dirname(_log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    file_handler = logging.FileHandler(_log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


# 模块级别的默认 logger，方便其他模块直接导入使用
default_logger = setup_logger()
