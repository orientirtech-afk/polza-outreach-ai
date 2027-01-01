"""
JSON-кэш, разделённый на неймспейсы (Phase 1).

- `raw`  — сырой краул сайта (текст, без LLM). Ключ — md5(домен).
- `llm`  — результаты обработки: модель + промпт + schema + версия входа.
           Ключ версионирован (см. `llm_key`), смена модели/промпта
           не отдаёт устаревшие результаты.

Путь: cache/<namespace>/<hash>.json. Старые плоские cache/<hash>.json
больше не читаются (свежий старт, миграция не нужна).
"""

import json
import hashlib
import logging
from pathlib import Path

from config import CACHE_DIR

logger = logging.getLogger(__name__)

NAMESPACES = ("raw", "llm")


def _namespace_dir(namespace: str) -> Path:
    if namespace not in NAMESPACES:
        raise ValueError(f"Unknown cache namespace: {namespace!r} (expected {NAMESPACES})")
    path = Path(CACHE_DIR) / namespace
    path.mkdir(exist_ok=True, parents=True)
    return path


def generate_key(value: str) -> str:
    """Стабильный ключ кэша — md5 от нижнего регистра домена без www."""
    value = (value or "").lower().strip().lstrip("/")
    value = value.replace("www.", "")
    return hashlib.md5(value.encode("utf-8")).hexdigest()


def get_cache_path(key: str, namespace: str = "raw") -> Path:
    return _namespace_dir(namespace) / f"{generate_key(key)}.json"


def load(key: str, namespace: str = "raw"):
    """Вернуть распарсенный JSON или None."""
    path = get_cache_path(key, namespace)
    if not path.exists():
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.warning(f"Cache read error {path}: {e}")
        return None


def save(key: str, data, namespace: str = "raw") -> None:
    """Сохранить данные в кэш (silent on error)."""
    path = get_cache_path(key, namespace)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"Cache save error {path}: {e}")


# =========================
# КЛЮЧИ
# =========================


def raw_key(website: str) -> str:
    """Ключ сырого краула — нормализованный домен."""
    from scraper import get_domain

    return get_domain(website) or (website or "").strip().lower()


def llm_key(website: str, model: str, prompt_version: str, schema_version: str,
            gen_emails: bool) -> str:
    """Версионированный ключ LLM-результата.

    Смена модели, версии промпта, схемы или режима (emails/noemails)
    даёт другой ключ — устаревший результат не подхватится.
    """
    domain = raw_key(website)
    mode = "emails" if gen_emails else "noemails"
    return f"llm|{domain}|{model}|{prompt_version}|{schema_version}|{mode}"
