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

Дополнительно:
- analyze_company_with_search() — fallback через web_search Z.AI,
  если основной скрапинг сайта ничего не дал (JS-сайты, Cloudflare, anti-bot).
  Включается только при config.USE_WEB_SEARCH = True (поддержка Z.AI API).
  Для других провайдеров (OpenAI, DeepSeek, Ollama) web_search отключён —
  LLM вернёт пустой результат для JS-сайтов.
"""

import json
import time
import logging

from openai import OpenAI

from config import (
    API_KEY, BASE_URL, MODEL, SEARCH_MODEL,
    LLM_MAX_RETRIES, LLM_RETRY_DELAY, USE_WEB_SEARCH,
)

logger = logging.getLogger(__name__)

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)


# =========================
# SYSTEM PROMPT
# =========================

SYSTEM_PROMPT = """Ты работаешь как Senior SDR в B2B email-outreach агентстве Polza Agency.
Твоя задача — проанализировать текст сайта компании и подготовить данные для холодного письма.

ВАЖНО: ВСЕГДА отвечай ТОЛЬКО на русском языке. Все поля в JSON должны быть на русском,
даже если исходный текст сайта частично на английском. Имена и бренды транслитерируй.

ЖЁСТКИЕ ПРАВИЛА:
1. Используй ТОЛЬКО информацию из присланного текста сайта.
2. Не придумывай факты, имена, цифры.
3. Если данных нет — верни null в соответствующем поле.
4. Не используй рекламные штампы: «лидер рынка», «инновационный», «лучший», «динамично развивающийся».
5. Поле `personalization` — это ОДНО предложение до 25 слов, содержащее конкретный факт о компании (продукт, отрасль, география, размер, кейс).
6. Поле `confidence` — число от 0.0 до 1.0, твоя уверенность в факте. Если нашёл конкретный факт — ставь 0.9-1.0. Если сомневаешься — 0.5-0.7. Если данных мало — 0.0.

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
# ANALYZE (основной путь — по тексту сайта)
# =========================


def analyze_company(text: str) -> dict:
    """Анализ сайта через LLM с ретраями."""
    if not text:
        return empty_result()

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
            result = json.loads(content)

            normalized = normalize_result(result)

            if not normalized.get("personalization"):
                logger.warning(
                    f"LLM returned empty personalization. "
                    f"Industry: {normalized.get('industry')}, "
                    f"text length: {len(text)}"
                )

            return normalized

        except Exception as e:
            logger.warning(f"LLM attempt {attempt + 1}/{LLM_MAX_RETRIES}: {e}")
            time.sleep(LLM_RETRY_DELAY)

    logger.error(f"LLM failed all {LLM_MAX_RETRIES} retries. Text length: {len(text)}")
    return empty_result()


# =========================
# ANALYZE WITH WEB-SEARCH (fallback для JS/anti-bot сайтов)
# =========================


SEARCH_SYSTEM_PROMPT = """Ты работаешь как Senior SDR в B2B email-outreach агентстве Polza Agency.

Твоя задача — найти информацию о компании через веб-поиск и подготовить данные
для холодного письма. Используй результаты поиска, чтобы найти конкретные факты.

ВАЖНО: ВСЕГДА отвечай ТОЛЬКО на русском языке. Все поля в JSON должны быть на русском,
даже если найденные источники на английском. Имена и бренды транслитерируй.

ЖЁСТКИЕ ПРАВИЛА:
1. Используй ТОЛЬКО факты из найденных поисковых результатов.
2. Не придумывай факты, имена, цифры.
3. Если данных нет — верни null в соответствующем поле.
4. Не используй рекламные штампы.
5. Поле `personalization` — это ОДНО предложение до 25 слов с конкретным фактом
   (продукт, отрасль, география, размер, кейс, недавняя новость).
6. Поле `confidence` — 0.9-1.0 если нашёл конкретный факт, 0.0 если данных мало.

Верни ТОЛЬКО валидный JSON:
{
  "company_summary": "краткое описание 1-2 предложения",
  "industry": "отрасль",
  "products": ["продукт1", "продукт2"],
  "markets": ["рынок1"],
  "decision_maker_name": null,
  "decision_maker_position": null,
  "personalization": "конкретный факт в одно предложение",
  "confidence": 0.0,
  "sources": ["url1", "url2"]
}
"""


def analyze_company_with_search(company_name: str, website: str = "") -> dict:
    """
    Анализ компании через web_search Z.AI — fallback, когда статический
    скрапинг сайта не дал текста (JS-сайты, Cloudflare, anti-bot).

    Использует модель SEARCH_MODEL (glm-4.5-flash стабильно поддерживает web_search).
    Включается только при config.USE_WEB_SEARCH = True.
    Для других провайдеров возвращает empty_result().
    """
    if not company_name:
        return empty_result()

    # Если web_search отключён (другой провайдер) — сразу возвращаем пустой результат.
    if not USE_WEB_SEARCH:
        logger.info(
            f"Web-search disabled (USE_WEB_SEARCH=False). "
            f"Skipping search for '{company_name}'."
        )
        return empty_result()

    user_msg = f"Компания: {company_name}"
    if website:
        user_msg += f"\nСайт: {website}"
    user_msg += "\n\nНайди через веб-поиск конкретные факты об этой компании и заполни JSON."

    for attempt in range(LLM_MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=SEARCH_MODEL,
                temperature=0,
                response_format={"type": "json_object"},
                tools=[{
                    "type": "web_search",
                    "web_search": {
                        "enable": True,
                        "search_result": True,
                    },
                }],
                messages=[
                    {"role": "system", "content": SEARCH_SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
            )
            content = response.choices[0].message.content
            result = json.loads(content)

            normalized = normalize_result(result)
            # Сохраняем источники, если LLM их вернул.
            sources = result.get("sources") if isinstance(result, dict) else None
            if isinstance(sources, list) and sources:
                normalized["sources"] = sources[:5]
            else:
                normalized["sources"] = []

            if normalized.get("personalization"):
                logger.info(
                    f"Web-search для '{company_name}': получена персонализация, "
                    f"confidence={normalized.get('confidence')}, "
                    f"sources={len(normalized['sources'])}"
                )
            else:
                logger.warning(
                    f"Web-search для '{company_name}': персонализация пустая. "
                    f"Industry={normalized.get('industry')}"
                )

            return normalized

        except Exception as e:
            logger.warning(
                f"Web-search attempt {attempt + 1}/{LLM_MAX_RETRIES} для '{company_name}': {e}"
            )
            time.sleep(LLM_RETRY_DELAY)

    logger.error(f"Web-search failed all {LLM_MAX_RETRIES} retries for '{company_name}'")
    return empty_result()


# =========================
# NORMALIZE
# =========================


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
        conf = float(raw.get("confidence", 0))
        # Если personalization есть, а confidence == 0 — это баг LLM, повышаем.
        if base["personalization"] and conf == 0:
            conf = 0.85
        base["confidence"] = conf
    except (TypeError, ValueError):
        base["confidence"] = 0.0 if not base["personalization"] else 0.85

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
        "sources": [],
    }
