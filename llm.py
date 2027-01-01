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

from config import ROLE_MODELS, LLM_MAX_RETRIES, LLM_RETRY_DELAY
from provider import make_client
from schemas import CompanyAnalysis

logger = logging.getLogger(__name__)

client = make_client()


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


def analyze_company(text: str, model: str | None = None) -> dict:
    """Анализ сайта через LLM с ретраями.

    `model` — модель роли extractor; по умолчанию ROLE_MODELS["extractor"]
    (правка конфига, не кода — Phase 2).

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
                model=model or ROLE_MODELS["extractor"],
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    # Весь краул целиком: scraper уже ограничивает
                    # MAX_TEXT_LENGTH; второй раз резать (text[:9000]) незачем.
                    {"role": "user", "content": text},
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


def _coerce_str(value) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _coerce_str_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


def _coerce_confidence(value) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0


JUDGE_SYSTEM_PROMPT = """Ты — строгий факт-чекер. Тебе даны текст сайта и анализ
другой модели. Проверь каждое утверждение анализа (industry, products,
markets, personalization) по тексту: есть ли оно там дословно по смыслу.
Не придумывай: если факта в тексте нет — supported=false и укажи проблему.

Дополнительные проверки:
1. Субъект персонализации: утверждение должно относиться к самой компании
   (её продукты, действия, цифры), а не к её клиентам или рынку в целом.
   Если субъект («вы запустили», «у вас есть») не совпадает с компанией —
   supported=false и укажи проблему.
2. Цифры, имена, даты: должны быть в тексте без переинтерпретации.
   «с 2001 года» про услугу — подтверждается только если так сказано прямо.

Верни ТОЛЬКО валидный JSON:
{"supported": true, "issues": []}
"""


def _parse_judge(content: str) -> dict:
    try:
        data = json.loads(content or "")
    except json.JSONDecodeError:
        return {"supported": False, "issues": ["unparsable judge response"]}
    if not isinstance(data, dict):
        return {"supported": False, "issues": ["judge response not an object"]}
    return {
        "supported": bool(data.get("supported")),
        "issues": [str(i) for i in (data.get("issues") or []) if str(i).strip()],
    }


def judge_facts(text: str, analysis: dict, model: str | None = None) -> dict:
    """Второй проход: поддерживается ли анализ текстом сайта.

    `model` — модель роли judge; по умолчанию ROLE_MODELS["judge"].
    Возвращает {"supported": bool, "issues": [...]}. При ошибке/пустом
    входе — supported=False (лучше пере-верить, чем поверить на слово).
    """
    if not text or not analysis:
        return {"supported": False, "issues": ["empty input"]}
    try:
        response = client.chat.completions.create(
            model=model or ROLE_MODELS["judge"],
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
                {"role": "user", "content": f"TEXT:\n{text}\n\nANALYSIS:\n{json.dumps(analysis, ensure_ascii=False)}"},
            ],
        )
        return _parse_judge(response.choices[0].message.content)
    except Exception as e:
        logger.warning(f"Judge failed: {e}")
        return {"supported": False, "issues": [f"judge error: {e}"]}


def normalize_result(raw: dict) -> dict:
    """Привести ответ LLM к форме `schemas.CompanyAnalysis`.

    Лёгкое приведение типов -> Pydantic-валидация. Невалидный ответ
    (не dict, confidence не числом и т.п.) -> `empty_result()`.
    """
    if not isinstance(raw, dict):
        return empty_result()

    candidate = {
        "company_summary": _coerce_str(raw.get("company_summary")),
        "industry": _coerce_str(raw.get("industry")),
        "products": _coerce_str_list(raw.get("products")),
        "markets": _coerce_str_list(raw.get("markets")),
        "decision_maker_name": _coerce_str(raw.get("decision_maker_name")),
        "decision_maker_position": _coerce_str(raw.get("decision_maker_position")),
        "personalization": _coerce_str(raw.get("personalization")),
        "confidence": _coerce_confidence(raw.get("confidence", 0)),
    }
    try:
        return CompanyAnalysis.model_validate(candidate).model_dump()
    except Exception as e:
        logger.warning(f"Schema validation failed: {e}")
        return empty_result()


def empty_result() -> dict:
    return CompanyAnalysis().model_dump()
