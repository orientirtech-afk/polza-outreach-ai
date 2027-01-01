"""
Генератор email-цепочки из 3 писем от Polza Agency.

Письмо 1: холодное знакомство. В тело встраивается плейсхолдер {{персонализация}}
          (именно кириллицей — как требует ТЗ). sending-сервис подставит
          реальную персонализацию при отправке.

Письмо 2: фоллоу-ап через 3 дня. Новый угол — кейс или выгода.

Письмо 3: фоллоу-ап через 5 дней. Мягкий выход.

Жёсткие ограничения:
- тело каждого письма ≤ 120 слов (проверяем post-factum и ретраим при превышении);
- без штампов;
- без выдуманных кейсов — только общие выгоды.
"""

import json
import time
import logging

from config import (
    ROLE_MODELS,
    LLM_MAX_RETRIES, LLM_RETRY_DELAY,
    EMAIL_MAX_WORDS, EMAIL_MAX_WORDS_HARD,
)
from provider import make_client

logger = logging.getLogger(__name__)

client = make_client()


# =========================
# SYSTEM PROMPT
# =========================

OUTREACH_PROMPT = """Ты — SDR агентства Polza Agency. Polza Agency помогает B2B-компаниям получать входящие заявки через холодный email-аутрич (сбор баз, копирайтинг цепочек, доставка, лидогенерация).

Напиши цепочку из 3 писем для целевой компании.

ПИСЬМО 1 (холодное знакомство):
- тема — короткая, без воды, ≤7 слов, на русском;
- тело — ≤120 слов;
- ОБЯЗАТЕЛЬНО вставь в тело ПЛАСХОЛДЕР {{персонализация}} (именно так, кириллицей, в двойных фигурных скобках) там, где должно идти персональное вступление;
- дальше: что делает Polza, конкретная выгода для этой компании, мягкий CTA (вопрос или созвон на 15 минут);
- без агрессивной продажи.

ПИСЬМО 2 (фоллоу-ап, +3 дня):
- тема — короткая, отсылает к первому письму, но не повторяет;
- тело — ≤120 слов;
- новый угол: например, что у Polza уже есть кейс в похожей отрасли или что мы экономим SDR-команде 20+ часов в неделю;
- без плейсхолдера;
- мягкий CTA.

ПИСЬМО 3 (фоллоу-ап, +5 дней):
- тема — нейтральная, прощальная;
- тело — ≤120 слов;
- мягкий выход: «если неактуально — напишите, уберу из базы», краткое напоминание о Polza;
- без давления.

ОБЩИЙ СТИЛЬ:
- русский язык;
- короткие предложения;
- человеческий тон, без маркетингового мусора;
- обращение на «вы»;
- подпись: «Имя SDR, Polza Agency».

ЗАПРЕЩЕНО ИСПОЛЬЗОВАТЬ:
- «лидер рынка», «уникальное решение», «революционный», «инновационный»;
- эмодзи;
- длинные вступления;
- выдуманные цифры/кейсы про саму компанию-получателя.

Верни ТОЛЬКО валидный JSON без markdown:
{
  "email_1": {"subject": "", "body": ""},
  "email_2": {"subject": "", "body": ""},
  "email_3": {"subject": "", "body": ""}
}
"""


# =========================
# BUILD USER MESSAGE
# =========================


def _user_message(company: dict) -> str:
    return f"""Компания: {company.get('company')}
Сайт: {company.get('website')}
Описание: {company.get('company_summary') or 'нет данных'}
Отрасль: {company.get('industry') or 'нет данных'}
Продукты: {', '.join(company.get('products') or []) or 'нет данных'}
Рынки: {', '.join(company.get('markets') or []) or 'нет данных'}
"""


# =========================
# VALIDATION
# =========================


def _count_words(text: str) -> int:
    if not text:
        return 0
    # плейсхолдер {{персонализация}} считаем за 1 слово
    cleaned = text.replace("{{персонализация}}", "X")
    return len(cleaned.split())


def _validate_emails(emails: dict) -> list[str]:
    """
    Возвращает список ошибок (пустой список = ок).
    Проверяет: наличие subject/body, длину body, наличие плейсхолдера в email_1.
    """
    errors = []

    for n in ("email_1", "email_2", "email_3"):
        block = emails.get(n) or {}
        subject = (block.get("subject") or "").strip()
        body = (block.get("body") or "").strip()

        if not subject:
            errors.append(f"{n}: пустая тема")
        if not body:
            errors.append(f"{n}: пустое тело")
            continue

        wc = _count_words(body)
        if wc > EMAIL_MAX_WORDS_HARD:
            errors.append(f"{n}: {wc} слов (лимит {EMAIL_MAX_WORDS})")

    if emails.get("email_1", {}).get("body", ""):
        if "{{персонализация}}" not in emails["email_1"]["body"]:
            errors.append("email_1: отсутствует плейсхолдер {{персонализация}}")

    return errors


# =========================
# GENERATE
# =========================


def generate_sequence(company: dict, model: str | None = None) -> dict:
    """Генерация цепочки писем с валидацией и ретраями.

    `model` — модель роли writer; по умолчанию ROLE_MODELS["writer"]
    (правка конфига, не кода — Phase 2).
    """
    user_msg = _user_message(company)

    for attempt in range(LLM_MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=model or ROLE_MODELS["writer"],
                temperature=0.4,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": OUTREACH_PROMPT},
                    {"role": "user", "content": user_msg},
                ],
            )
            content = response.choices[0].message.content
            emails = json.loads(content)

            errors = _validate_emails(emails)
            if not errors:
                return emails

            logger.info(f"Outreach attempt {attempt + 1}: validation errors: {errors}")
            # передаём ошибки в следующий заход как контекст
            user_msg = _user_message(company) + (
                f"\n\nПРЕДЫДУЩАЯ ПОПЫТКА ИМЕЛА ОШИБКИ: {'; '.join(errors)}. "
                f"Исправь и верни заново."
            )

        except Exception as e:
            logger.warning(f"Outreach generation error attempt {attempt + 1}: {e}")
            time.sleep(LLM_RETRY_DELAY)

    # Если все ретраи провалились — возвращаем шаблонный fallback.
    logger.error("Outreach: все попытки провалились, возвращаем fallback")
    return _fallback(company)


def _fallback(company: dict) -> dict:
    """Минимальная цепочка, если LLM не справился. Не идеально, но валидно по структуре."""
    return {
        "email_1": {
            "subject": "Polza Agency — заявки через холодные рассылки",
            "body": (
                "{{персонализация}}\n\n"
                "Мы — Polza Agency, делаем холодный email-аутрич для B2B-компаний: "
                "собираем базу, пишем цепочки, доставляем письма, доводим до встречи.\n\n"
                "Сейчас ищете новые каналы привлечения клиентов? Если да — спишемся на 15 минут, "
                "покажу, как это работает в вашей нише.\n\n"
                "SDR, Polza Agency"
            ),
        },
        "email_2": {
            "subject": "Re: Polza Agency",
            "body": (
                "Возвращаюсь к прошлому письму.\n\n"
                "Обычно к нам приходят B2B-команды, у которых SDR тратят 15+ часов в неделю "
                "на ручной поиск и персонализацию. Мы забираем это на себя и поднимаем "
                "количество встреч в 2-3 раза за счёт лучшей базы и цепочек.\n\n"
                "Дайте знать, если интересно — пришлю короткий план под ваш продукт.\n\n"
                "SDR, Polza Agency"
            ),
        },
        "email_3": {
            "subject": "Закрываю цепочку",
            "body": (
                "Понимаю, что не всегда удаётся ответить сразу. "
                "Больше вас не дёргаю — если холодный аутрич станет актуален, "
                "напишите в ответ на любое из писем, вернусь в течение дня.\n\n"
                "Хорошей недели,\nSDR, Polza Agency"
            ),
        },
    }
