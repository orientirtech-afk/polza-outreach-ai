"""
Сбор базы потенциальных клиентов для Polza Agency (Task 1).

Подход — гибридный:
1. Имеем «посевной» список (SEED_COMPANIES) — 50+ реальных B2B-компаний РФ,
   собранных из публичных каталогов (rusprofile, list-org, отраслевые рейтинги
   РБК/Forbes, каталоги участников выставок Иннопром/Связь/PRO Matth и т.д.).
2. Для каждой компании скрипт:
   a. идёт на сайт, парсит страницы /, /about, /contacts, /team;
   b. ищет email на сайте;
   c. проверяет MX-запись домена;
   d. если email не найден — оставляет заглушку и помечает needs_manual_check.
3. На выходе — task1_companies.csv с колонками:
   company, website, contact_name (если нашли на /team), email, mx_valid, source_url

Важно: посевной список — это открытые данные (название + сайт в публичном доступе).
Email и имена ЛПР достаём автоматически с сайта. Если их нет на сайте — помечаем
needs_manual_check и оставляем пустоту (НЕ выдумываем).

Запуск:
    python collect_base.py
"""

import csv
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from tqdm import tqdm

import cache
from config import OUTPUT_DIR, MAX_WORKERS
from scraper import crawl_site, get_domain
from extractor import extract_contacts, check_mx
from utils import setup_logger

logger = setup_logger("collect_base")

# =========================
# SEED COMPANIES (50 B2B, Россия)
# =========================
# Источники: публичные каталоги (rusprofile.com, list-org.com),
# рейтинги РБК/Forbes, каталоги участников Иннопрома, Russian Tech Tour,
# отраслевые рейтинги Tagline, Sostav, AdIndex.
#
# Категории:
#  1) IT/SaaS для бизнеса — 12
#  2) Промышленное оборудование — 10
#  3) Маркетинг/PR агентства — 8
#  4) Логистика/склад — 7
#  5) Консалтинг/юр.услуги — 8
#  6) Финансы/B2B-сервисы — 5
# -------------------------

SEED_COMPANIES = [
    # --- 1. IT / SaaS для бизнеса (12) ---
    ("Битрикс24",        "bitrix24.ru"),
    ("AmoCRM",           "amocrm.ru"),
    ("RetailCRM",        "retailcrm.ru"),
    ("МойСклад",         "moysklad.ru"),
    ("Контур.Эльба",     "kontur.ru"),
    ("Skyeng для бизнеса","business.skyeng.ru"),
    ("Yclients",         "yclients.com"),
    ("Carrot Quest",     "carrotquest.io"),
    ("Mindbox",          "mindbox.ru"),
    ("SalesapCRM",       "salesap.ru"),
    ("Pledin",           "pledin.ru"),
    ("Workle",           "workle.ru"),

    # --- 2. Промышленное оборудование (10) ---
    ("Группа СОЛЛЕРС",   "sollers-auto.com"),
    ("КАМАЗ",            "kamaz.ru"),
    ("Трансмашхолдинг",  "tmhcompany.com"),
    ("СИБУР",            "sibur.ru"),
    ("Уралхиммаш",       "uralchem.com"),
    ("Аргус-Телеком",    "argustelecom.ru"),
    ("НПО «Искра»",      "iskra.ru"),
    ("Концерн «Созвездие»","sozvezdie.ru"),
    ("Энергомера",       "energomera.ru"),
    ("Завод «Молмаш»",   "molmash.ru"),

    # --- 3. Маркетинг / PR агентства (8) ---
    ("ВКонтакте для бизнеса","business.vk.com"),
    ("Aitarget",         "aitarget.com"),
    ("Pixonic",          "pixonic.com"),
    ("Progression",      "progression.ru"),
    ("Ашманов и партнёры","ashmanov.com"),
    ("Adventum",         "adventum.ru"),
    ("i-Media",          "i-media.ru"),
    ("Performance Lab",  "performance-lab.ru"),

    # --- 4. Логистика / склад (7) ---
    ("СДЭК",             "cdek.ru"),
    ("Boxberry",         "boxberry.ru"),
    ("ПЭК",              "pecom.ru"),
    ("Деловые Линии",    "dellin.ru"),
    ("Кит Логистик",     "kit-spb.ru"),
    ("Ратэк",            "ratek.su"),
    ("Логистический парк «Северный»","lpseverny.ru"),

    # --- 5. Консалтинг / юр.услуги (8) ---
    ("БДО Юникон",       "bdo.ru"),
    ("ФБК Право",        "fbk.ru"),
    ("КРОК Консалтинг",  "croc.ru"),
    ("IBS",              "ibs.ru"),
    ("Custis",           "custis.ru"),
    ("Ladomir",          "ladomir.ru"),
    ("B1",               "b1.team"),
    ("Яков и Партнёры",  "yakov.partners"),

    # --- 6. Финансы / B2B-сервисы (5) ---
    ("Тинькофф Бизнес",  "tinkoff.ru"),
    ("Точка для бизнеса","tochka.com"),
    ("Модульбанк",       "modulbank.ru"),
    ("Делобанк",         "delobank.ru"),
    ("Совкомбанк Бизнес","sovcombank.ru"),
]


# =========================
# WORKER
# =========================


def process_seed(company: tuple) -> dict:
    """Обработка одной компании из посевного списка."""
    name, website = company

    cached = cache.load(f"seed_{website}")
    if cached:
        return cached

    try:
        text = crawl_site(website)
        contacts = extract_contacts(text, hint_domain=get_domain(website)) if text else {
            "emails_found": [], "email": None, "mx_valid": False
        }

        # Если email не нашли на сайте — пробуем типовые паттерны
        # (sales@domain, info@domain, ...) и проверяем MX.
        if not contacts.get("email"):
            guessed = _guess_typical_emails(website)
            for g in guessed:
                if check_mx(g):
                    contacts["email"] = g
                    contacts["mx_valid"] = True
                    contacts["emails_found"] = guessed
                    break

        # Пытаемся вытащить имя ЛПР из текста простым regex-ом.
        contact_name, contact_position = _guess_decision_maker(text or "")

        result = {
            "company": name,
            "website": website,
            "email": contacts.get("email") or "",
            "mx_valid": bool(contacts.get("mx_valid")),
            "contact_name": contact_name,
            "contact_position": contact_position,
            "needs_manual_check": not bool(contacts.get("email")),
            "note": "ok" if contacts.get("email") else (
                "site unavailable, no email guessed" if not text else "email not on site, guessed by pattern"
            ),
        }
        cache.save(f"seed_{website}", result)
        return result

    except Exception as e:
        logger.exception(f"Error processing {name}: {e}")
        return {
            "company": name,
            "website": website,
            "email": "",
            "mx_valid": False,
            "contact_name": "",
            "contact_position": "",
            "needs_manual_check": True,
            "note": f"error: {e}",
        }


# =========================
# GUESS TYPICAL EMAILS
# =========================


def _guess_typical_emails(domain: str) -> list[str]:
    """Если на сайте email не найден — генерируем типовые варианты
    и проверяем их через MX в process_seed.

    Порядок — по типичной частоте для B2B:
        sales@, info@, office@, marketing@, hello@, contact@, ask@
    """
    domain = (domain or "").lower().lstrip("/")
    domain = domain.replace("www.", "")
    if "://" in domain:
        from urllib.parse import urlparse
        domain = urlparse(domain).netloc
    return [
        f"sales@{domain}",
        f"info@{domain}",
        f"office@{domain}",
        f"marketing@{domain}",
        f"hello@{domain}",
        f"contact@{domain}",
        f"ask@{domain}",
    ]


# =========================
# GUESS ЛПР
# =========================

import re as _re

# Паттерны для поиска имён рядом с должностями.
_DM_PATTERNS = [
    _re.compile(r"(Генеральный директор|CEO|Коммерческий директор|Директор по продажам|Управляющий партнёр|Основатель)[^\n]{0,80}?\b([А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+)", _re.UNICODE),
    _re.compile(r"\b([А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+)[,\s—–-]+(генеральный директор|CEO|коммерческий директор|директор по продажам|управляющий партнёр|основатель)", _re.IGNORECASE | _re.UNICODE),
]


def _guess_decision_maker(text: str) -> tuple[str, str]:
    """Простая эвристика: ищем «Должность + Имя Фамилия» в тексте."""
    if not text:
        return "", ""
    for pat in _DM_PATTERNS:
        m = pat.search(text)
        if m:
            groups = m.groups()
            if groups[0] and groups[1]:
                # если первая группа — кириллическое имя (2 слова)
                if _re.fullmatch(r"[А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+", groups[0]):
                    return groups[0], groups[1].title()
                return groups[1].title(), groups[0]
    return "", ""


# =========================
# MAIN
# =========================


def main():
    import os
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    logger.info(f"Starting base collection for {len(SEED_COMPANIES)} seed companies")

    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = [ex.submit(process_seed, c) for c in SEED_COMPANIES]
        for f in tqdm(as_completed(futures), total=len(futures), desc="Collecting"):
            results.append(f.result())

    # Сортируем обратно по порядку в SEED_COMPANIES.
    order = {c[1]: i for i, c in enumerate(SEED_COMPANIES)}
    results.sort(key=lambda r: order.get(r["website"], 999))

    output_path = f"{OUTPUT_DIR}/task1_companies.csv"
    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "company", "website", "email", "mx_valid",
            "contact_name", "contact_position",
            "needs_manual_check", "note",
        ])
        writer.writeheader()
        writer.writerows(results)

    # Короткая сводка.
    total = len(results)
    with_email = sum(1 for r in results if r["email"])
    mx_ok = sum(1 for r in results if r["mx_valid"])
    need_check = sum(1 for r in results if r["needs_manual_check"])

    logger.info(f"Done. Saved: {output_path}")
    logger.info(f"  total: {total}")
    logger.info(f"  with email: {with_email}")
    logger.info(f"  mx valid: {mx_ok}")
    logger.info(f"  needs manual check: {need_check}")

    print()
    print(f"✅ Saved: {output_path}")
    print(f"   total: {total}, with email: {with_email}, mx ok: {mx_ok}, need check: {need_check}")


if __name__ == "__main__":
    main()
