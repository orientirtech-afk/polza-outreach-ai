"""
Простой JSON-кэш по домену.

Зачем: при повторных запусках не дёргать LLM и не ходить заново на сайт,
если результат уже есть. Ключ — md5(нормализованный домен).

Кэш хранится в cache/<hash>.json.
"""

import json
import hashlib
import logging
from pathlib import Path

from config import CACHE_DIR

logger = logging.getLogger(__name__)

Path(CACHE_DIR).mkdir(exist_ok=True, parents=True)


def generate_key(value: str) -> str:
    """Стабильный ключ кэша — md5 от нижнего регистра домена без www."""
    value = (value or "").lower().strip().lstrip("/")
    value = value.replace("www.", "")
    return hashlib.md5(value.encode("utf-8")).hexdigest()


def get_cache_path(key: str) -> Path:
    return Path(CACHE_DIR) / f"{key}.json"


def load(key: str):
    """Вернуть распарсенный JSON или None."""
    path = get_cache_path(generate_key(key))
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Cache read error {path}: {e}")
        return None


def save(key: str, data) -> None:
    """Сохранить данные в кэш (silent on error)."""
    path = get_cache_path(generate_key(key))
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"Cache save error {path}: {e}")
