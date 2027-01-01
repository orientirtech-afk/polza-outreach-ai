"""
LLM-анализатор компании.

На вход: текст со страниц сайта.
На выход: структурированный JSON с описанием компании, продуктами, ЛПР,
строкой персонализации (для первого холодного письма).

Контроль галлюцинаций:
- температура 0;
- явный запрет на выдуманные факты в промпте;
- разрешение вернуть null, если данных нет;
- JSON-mode response_format.
"""

import json
import time
import logging

from openai import OpenAI

from config import API_KEY, BASE_URL, MODEL, LLM_MAX_RETRIES, LLM_RETRY_DELAY

logger = logging.getLogger(__name__)

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)


# =========================
# SYSTEM PROMPT
# =========================

SYSTEM_PROMPT = """Ты работаешь как Senior SDR в B2B email-outreach агентстве Polza Agency.
Твоя задача — проанализировать текст сайта компании и подготовить данные для холодного письма.

ЖЁСТКИЕ ПРАВИЛА:
1. Используй ТОЛЬКО информацию из присланного текста сайта.
2. Не придумывай факты, имена, цифры.
3. Если данных нет — верни null в соответствующем поле.
4. Не используй рекламные штампы: «лидер рынка», «инновационный», «лучший», «динамично развивающийся».
5. Поле `personalization` — это ОДНО предложение до 25 слов, содержащее конкретный факт о компании (продукт, отрасль, география, размер, кейс).

Примеры good personalization:
- «Увидел, что вы производите гидравлические прессы для автопрома.»
- «Вы запустили платформу интеграции с 1С для производственных компаний.»
- «У вас офисы в 4 городах России и собственный сервисный центр.»

Примеры bad personalization (НЕЛЬЗЯ):
- «Вы успешная компания.»
- «Вы лидер рынка.»
- «Ваши решения инновационны.»

Верни ТОЛЬКО валидный JSON, без markdown, без пояснений.

Формат:
{
  "company_summary": "краткое описание 1-2 предложения",
  "industry": "отрасль",
  "products": ["продукт1", "продукт2"],
  "markets": ["рынок1"],
  "decision_maker_name": null,
  "decision_maker_position": null,
  "personalization": "конкретный факт в одно предложение",
  "confidence": 0.0
}
"""


# =========================
# ANALYZE
# =========================


# Маркеры отказа модели (эвристика, только для статуса refused).
_REFUSAL_MARKERS = (
    "i cannot", "i can't", "i can’t", "as an ai", "i'm sorry",
    "i am sorry", "unable to", "not able to",
)


def detect_refusal(content: str) -> bool:
    """Ответ не JSON и похоже на отказ модели, а не на битый JSON."""
    if not content:
        return False
    head = content.strip().lower()[:200]
    return any(m in head for m in _REFUSAL_MARKERS)


def _with_status(result: dict, status: str) -> dict:
    result["_status"] = status
    return result


def analyze_company(text: str) -> dict:
    """Анализ сайта через LLM с ретраями.

    Возвращаемый dict дополнительно несёт `_status` (status.OK /
    REFUSED / BAD_JSON / LLM_EMPTY) — main.py превращает его в статус
    строки. Ключ `_status` в CSV не попадает: main собирает поля явно.
    """
    if not text:
        return _with_status(empty_result(), "llm_empty")

    last_was_json_error = False
    for attempt in range(LLM_MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": text[:9000]},
                ],
            )
            content = response.choices[0].message.content
            try:
                result = json.loads(content)
            except json.JSONDecodeError:
                if detect_refusal(content or ""):
                    return _with_status(empty_result(), "refused")
                last_was_json_error = True
                raise

            # Нормализуем null-ы и обязательные ключи.
            return _with_status(normalize_result(result), "ok")

        except Exception as e:
            logger.warning(f"LLM attempt {attempt + 1}/{LLM_MAX_RETRIES}: {e}")
            time.sleep(LLM_RETRY_DELAY)

    status = "bad_json" if last_was_json_error else "llm_empty"
    return _with_status(empty_result(), status)


def normalize_result(raw: dict) -> dict:
    """Гарантируем, что все ключи присутствуют и корректного типа."""
    base = empty_result()
    if not isinstance(raw, dict):
        return base

    base["company_summary"] = (raw.get("company_summary") or "").strip() or None
    base["industry"] = (raw.get("industry") or "").strip() or None

    products = raw.get("products") or []
    base["products"] = products if isinstance(products, list) else []

    markets = raw.get("markets") or []
    base["markets"] = markets if isinstance(markets, list) else []

    dm_name = raw.get("decision_maker_name")
    base["decision_maker_name"] = dm_name.strip() if isinstance(dm_name, str) and dm_name.strip() else None

    dm_pos = raw.get("decision_maker_position")
    base["decision_maker_position"] = dm_pos.strip() if isinstance(dm_pos, str) and dm_pos.strip() else None

    pers = raw.get("personalization")
    base["personalization"] = pers.strip() if isinstance(pers, str) and pers.strip() else None

    try:
        base["confidence"] = float(raw.get("confidence", 0))
    except (TypeError, ValueError):
        base["confidence"] = 0.0

    return base


def empty_result() -> dict:
    return {
        "company_summary": None,
        "industry": None,
        "products": [],
        "markets": [],
        "decision_maker_name": None,
        "decision_maker_position": None,
        "personalization": None,
        "confidence": 0.0,
    }
