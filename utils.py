"""
Утилиты логирования.

Используем простой setup — пишем в файл + дублируем в stdout.
Хендлеры устанавливаются на корневой логгер, чтобы ВСЕ модули
(llm, scraper, extractor, cache и т.д.) автоматически писали
в logs/run.log и в консоль.

Принцип: logging.getLogger(__name__) в каждом модуле создаёт
дочерний логгер, который через propagate=True поднимает сообщения
до корневого логгера (root), где и работают наши хендлеры.
"""

import logging
import sys

from config import LOG_FILE


def setup_logger(name: str = "polza") -> logging.Logger:
    """
    Конфигурирует корневой логгер с двумя хендлерами:
    - файловый (logs/run.log)
    - консольный (stdout)

    Все дочерние логгеры (из llm.py, scraper.py, extractor.py, cache.py)
    автоматически наследуют эти хендлеры через propagate=True.

    Параметр `name` возвращает именованный логгер для совместимости
    с вызывающими модулями (main.py, collect_base.py, verify_mismatches.py).
    """
    root = logging.getLogger()

    # Не добавляем хендлеры повторно при многократном вызове.
    if not root.handlers:
        root.setLevel(logging.INFO)

        fmt = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        )

        # Файл.
        file_h = logging.FileHandler(LOG_FILE, encoding="utf-8")
        file_h.setFormatter(fmt)
        root.addHandler(file_h)

        # Консоль.
        console_h = logging.StreamHandler(sys.stdout)
        console_h.setFormatter(fmt)
        root.addHandler(console_h)

    # Именованный логгер — просто прокси, хендлеры на root.
    logger = logging.getLogger(name)
    return logger
