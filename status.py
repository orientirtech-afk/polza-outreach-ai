"""
Таксономия статусов обработки одной компании (Phase 1).

Раньше ошибки, rate limit, no facts и fallback сливались в пустые
значения или одну строку `error`. Теперь каждая строка результата
несёт явный `status`, а `error` — только человекочитаемую причину.

Статусы:
    ok               — обработано, personalization есть
    no_website       — во входе нет website
    site_unavailable — ни одна страница сайта не загрузилась
    no_contacts      — сайт есть, но email не найден (обработка идёт дальше)
    refused          — модель отказалась отвечать (не JSON, маркеры отказа)
    bad_json         — ответ LLM не распарсился как JSON после всех попыток
    llm_empty        — LLM вернула пустой результат / пустой вход
    error            — неожиданное исключение
"""

OK = "ok"
NO_WEBSITE = "no_website"
SITE_UNAVAILABLE = "site_unavailable"
NO_CONTACTS = "no_contacts"
REFUSED = "refused"
BAD_JSON = "bad_json"
LLM_EMPTY = "llm_empty"
ERROR = "error"

ALL = (OK, NO_WEBSITE, SITE_UNAVAILABLE, NO_CONTACTS, REFUSED, BAD_JSON, LLM_EMPTY, ERROR)

# Порядок приоритетов: чем выше индекс, тем «хуже» статус.
# Итоговый статус строки — худший из встретившихся на этапах.
_PRIORITY = {
    OK: 0,
    NO_CONTACTS: 1,
    LLM_EMPTY: 2,
    BAD_JSON: 3,
    REFUSED: 4,
    SITE_UNAVAILABLE: 5,
    NO_WEBSITE: 6,
    ERROR: 7,
}


def annotate(result: dict, status: str, error=None) -> dict:
    """Проставить status (и error, если дан) в результат. Возвращает сам dict."""
    result["status"] = status
    if error:
        result["error"] = error
    return result


def worst(*statuses: str) -> str:
    """Худший из переданных статусов (по _PRIORITY). Неизвестный — ERROR."""
    known = [s for s in statuses if s in _PRIORITY]
    if not known:
        return ERROR
    return max(known, key=lambda s: _PRIORITY[s])


def is_error_status(status: str) -> bool:
    """Статусы, которые не кэшируем в LLM-кэш (вход/сайт, а не результат)."""
    return status in (ERROR, NO_WEBSITE, SITE_UNAVAILABLE)
