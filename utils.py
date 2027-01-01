"""
Утилиты логирования.

Используем простой setup — пишем в файл + дублируем в stdout.
"""

import logging
import sys

from config import LOG_FILE


def setup_logger(name: str = "polza") -> logging.Logger:
    """
    Возвращает логгер с двумя хендлерами:
    - файловый (logs/run.log)
    - консольный (stdout)
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)

    fmt = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    # Файл.
    file_h = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_h.setFormatter(fmt)
    logger.addHandler(file_h)

    # Консоль.
    console_h = logging.StreamHandler(sys.stdout)
    console_h.setFormatter(fmt)
    logger.addHandler(console_h)

    return logger
