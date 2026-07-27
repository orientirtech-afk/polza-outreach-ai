"""
Task 4: проверка «их» базы на подставы + персонализация.

Принимает CSV в формате: company, email, website
Делает:
1. Для каждой строки проверяет, что домен email совпадает с доменом сайта.
2. Если не совпадает — помечает domain_mismatch=True.
3. Парсит сайт, ищет корректный email на нём.
4. Если находит — подставляет в поле email_corrected и помечает email_corrected=True.
5. Параллельно генерит персонализацию через LLM.
6. На выходе: task4_verified.csv со столбцами:
   company, original_email, original_website, domain_mismatch,
   email_corrected, corrected_email, mx_valid, personalization,
   industry, decision_maker, note

Запуск:
    python verify_mismatches.py --input task4_input.csv --output output/task4_verified.csv
"""

import argparse
import os
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
from tqdm import tqdm

import cache
from config import OUTPUT_DIR, MAX_WORKERS
from scraper import crawl_site, get_domain
from extractor import extract_contacts, check_mx, email_matches_domain
from llm import analyze_company, analyze_company_with_search
from utils import setup_logger

logger = setup_logger("verify")


# =========================
# WORKER
# =========================


def verify_company(row: dict, skip_llm: bool = False) -> dict:
    """Обработка одной строки из их базы.

    skip_llm=True — пропускает LLM-персонализацию (для быстрого прогона
    только на детект подстав).
    """
    name = (row.get("company") or "").strip()
    original_email = (row.get("email") or "").strip()
    original_website = (row.get("website") or "").strip()

    cache_key = f"verify_{original_website}_{original_email}_{'no_llm' if skip_llm else 'llm'}"
    cached = cache.load(cache_key)
    if cached:
        return cached

    result = {
        "company": name,
        "original_email": original_email,
        "original_website": original_website,
        "domain_mismatch": False,
        "email_corrected": False,
        "corrected_email": "",
        "mx_valid": False,
        "industry": "",
        "decision_maker_name": "",
        "decision_maker_position": "",
        "personalization": "",
        "llm_source": "",
        "note": "",
    }

    # 1. Проверяем домен email vs домен сайта.
    if original_email and original_website:
        if not email_matches_domain(original_email, original_website):
            result["domain_mismatch"] = True
            result["note"] = f"email domain ({original_email.split('@')[-1]}) != website domain ({get_domain(original_website)})"
            logger.info(f"[{name}] MISMATCH: {result['note']}")

    # 2. Парсим сайт, ищем персонализацию и (если надо) корректный email.
    try:
        text = crawl_site(original_website)
        if not text:
            # Fallback: сайт недоступен (JS/anti-bot) — пробуем web-search
            # только для LLM-персонализации. Email-коррекцию в этом случае не делаем.
            if not skip_llm:
                logger.info(f"[{name}] Site unavailable, falling back to web-search")
                ai = analyze_company_with_search(name, original_website)
                result["industry"] = ai.get("industry") or ""
                result["decision_maker_name"] = ai.get("decision_maker_name") or ""
                result["decision_maker_position"] = ai.get("decision_maker_position") or ""
                result["personalization"] = ai.get("personalization") or ""
                result["llm_source"] = "web_search"
            else:
                result["llm_source"] = ""
            result["note"] = (result["note"] + "; " if result["note"] else "") + "site unavailable"
            if not result["personalization"] and not skip_llm:
                result["note"] += "; web_search empty"
            cache.save(cache_key, result)
            return result

        # 3. Если есть мисматч — пробуем найти правильный email на сайте.
        if result["domain_mismatch"]:
            contacts = extract_contacts(text, hint_domain=get_domain(original_website))
            site_emails = [e for e in contacts.get("emails_found", [])
                           if email_matches_domain(e, original_website)]
            if site_emails:
                result["corrected_email"] = site_emails[0]
                result["email_corrected"] = True
                result["mx_valid"] = check_mx(site_emails[0])
                result["note"] += f"; corrected to {site_emails[0]}"
            else:
                result["note"] += "; correction not found on site"
        else:
            # Если домены совпадают — проверяем MX исходного email.
            result["mx_valid"] = check_mx(original_email)

        # 4. LLM-персонализация (опционально).
        if not skip_llm:
            ai = analyze_company(text)
            result["industry"] = ai.get("industry") or ""
            result["decision_maker_name"] = ai.get("decision_maker_name") or ""
            result["decision_maker_position"] = ai.get("decision_maker_position") or ""
            result["personalization"] = ai.get("personalization") or ""
            result["llm_source"] = "site_text"

        if not result["note"]:
            result["note"] = "ok"

        cache.save(cache_key, result)
        return result

    except Exception as e:
        logger.exception(f"[{name}] Error: {e}")
        result["note"] = f"error: {e}"
        return result


# =========================
# MAIN
# =========================


def main():
    parser = argparse.ArgumentParser(description="Polza Task 4 — verify mismatches")
    parser.add_argument("--input", "-i", required=True, help="path to input CSV (company,email,website)")
    parser.add_argument("--output", "-o", required=True, help="path to output CSV")
    parser.add_argument("--skip-llm", action="store_true", help="skip LLM personalization (fast mode: only detect mismatches)")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)

    df = pd.read_csv(args.input)
    records = df.to_dict("records")
    logger.info(f"Loaded {len(records)} companies from {args.input}")
    logger.info(f"Skip LLM: {args.skip_llm}")

    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = [ex.submit(verify_company, r, args.skip_llm) for r in records]
        for f in tqdm(as_completed(futures), total=len(futures), desc="Verifying"):
            results.append(f.result())

    # Сортируем обратно по входному порядку.
    order = {(r.get("company") or "", r.get("website") or ""): i for i, r in enumerate(records)}
    results.sort(key=lambda r: order.get((r.get("company") or "", r.get("original_website") or ""), 999))

    out_df = pd.DataFrame(results)
    out_df.to_csv(args.output, index=False, encoding="utf-8-sig")

    # Сводка.
    total = len(results)
    mismatch = sum(1 for r in results if r.get("domain_mismatch"))
    corrected = sum(1 for r in results if r.get("email_corrected"))
    with_pers = sum(1 for r in results if r.get("personalization"))
    via_search = sum(1 for r in results if r.get("llm_source") == "web_search")

    logger.info(f"Done. Saved: {args.output}")
    logger.info(f"  total: {total}")
    logger.info(f"  domain mismatches detected: {mismatch}")
    logger.info(f"  emails corrected from site: {corrected}")
    logger.info(f"  with personalization: {with_pers}")
    logger.info(f"  via web_search: {via_search}, via site_text: {total - via_search - (total - with_pers)}")

    print()
    print(f"✅ Saved: {args.output}")
    print(f"   total: {total}, mismatches: {mismatch}, corrected: {corrected}, with_pers: {with_pers}")
    print(f"   via web_search: {via_search}")


if __name__ == "__main__":
    main()
