"""
Главный пайплайн персонализации (Task 2).

Принимает CSV: company, website[, email]
Возвращает CSV с дополнительными колонками:
    industry, products, markets, decision_maker_name, decision_maker_position,
    personalization, confidence,
    email_1_subject, email_1_body,
    email_2_subject, email_2_body,
    email_3_subject, email_3_body

Запуск:
    python main.py --input task1_companies.csv --output output/task2_personalized.csv
    python main.py --input task1_companies.csv --output output/task2_personalized.csv --no-emails

Если входной файл уже содержит колонку email — используем её,
но всё равно проверяем MX. Если колонки нет — ищем email на сайте.
Флаг --no-emails пропускает генерацию цепочки писем (для скорости / когда нужна только персонализация).
"""

import argparse
import csv
import os
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
from tqdm import tqdm

import cache
import status as status_mod
from config import OUTPUT_DIR, MAX_WORKERS, MODEL, PROMPT_VERSION, SCHEMA_VERSION
from scraper import crawl_site_with_status, get_domain
from extractor import extract_contacts, check_mx
from llm import analyze_company
from outreach import generate_sequence
from utils import setup_logger

logger = setup_logger("main")


# =========================
# WORKER
# =========================


def process_company(row: dict, gen_emails: bool = True) -> dict:
    """Полный цикл обработки одной строки."""
    name = (str(row.get("company") or "")).strip()
    website = (str(row.get("website") or "")).strip()
    existing_email = (str(row.get("email") or "")).strip()
    if existing_email == "nan":
        existing_email = ""

    if not website:
        return status_mod.annotate({**row}, status_mod.NO_WEBSITE, "no website")

    llm_cache_key = cache.llm_key(website, MODEL, PROMPT_VERSION, SCHEMA_VERSION, gen_emails)
    cached = cache.load(llm_cache_key, namespace="llm")
    if cached:
        return cached

    try:
        # 1. Сырой краул: сначала из raw-кэша, иначе живой обход.
        text = cache.load(cache.raw_key(website), namespace="raw")
        if text:
            text = text.get("text") if isinstance(text, dict) else text
        crawl_status = status_mod.OK
        if not text:
            text, crawl_status = crawl_site_with_status(website)
            if text:
                cache.save(cache.raw_key(website), {"text": text}, namespace="raw")
        if not text:
            return status_mod.annotate({**row}, crawl_status, "site unavailable")

        # 2. Email-контакты.
        contact_status = status_mod.OK
        if existing_email:
            mx = check_mx(existing_email)
            contacts = {"email": existing_email, "mx_valid": mx, "emails_found": []}
        else:
            contacts = extract_contacts(text, hint_domain=get_domain(website))
            if not contacts.get("email") and not contacts.get("emails_found"):
                contact_status = status_mod.NO_CONTACTS

        # 3. LLM-анализ.
        ai = analyze_company(text)
        ai_status = ai.pop("_status", status_mod.OK)

        # 4. Email-цепочка.
        emails = {}
        if gen_emails:
            company_for_outreach = {
                "company": name,
                "website": website,
                **ai,
            }
            emails = generate_sequence(company_for_outreach)

        # 5. Склейка результата: итоговый статус — худший из этапов.
        final_status = status_mod.worst(crawl_status, contact_status, ai_status)
        result = {
            "company": name,
            "website": website,
            "status": final_status,
            "email": contacts.get("email") or "",
            "mx_valid": bool(contacts.get("mx_valid")),
            "industry": ai.get("industry"),
            "products": ", ".join(ai.get("products") or []),
            "markets": ", ".join(ai.get("markets") or []),
            "decision_maker_name": ai.get("decision_maker_name"),
            "decision_maker_position": ai.get("decision_maker_position"),
            "personalization": ai.get("personalization"),
            "confidence": ai.get("confidence"),
        }

        if gen_emails:
            for n in ("email_1", "email_2", "email_3"):
                block = emails.get(n, {}) or {}
                result[f"{n}_subject"] = block.get("subject", "")
                result[f"{n}_body"] = block.get("body", "")

        if not status_mod.is_error_status(final_status):
            cache.save(llm_cache_key, result, namespace="llm")
        return result

    except Exception as e:
        logger.exception(f"Error processing {name} ({website}): {e}")
        return status_mod.annotate({**row}, status_mod.ERROR, str(e))


# =========================
# MAIN
# =========================


def main():
    parser = argparse.ArgumentParser(description="Polza Outreach AI — main pipeline")
    parser.add_argument("--input", "-i", required=True, help="path to input CSV")
    parser.add_argument("--output", "-o", required=True, help="path to output CSV")
    parser.add_argument("--no-emails", action="store_true", help="skip email sequence generation")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)

    df = pd.read_csv(args.input)
    records = df.to_dict("records")
    logger.info(f"Loaded {len(records)} companies from {args.input}")

    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = [ex.submit(process_company, r, not args.no_emails) for r in records]
        for f in tqdm(as_completed(futures), total=len(futures), desc="Processing"):
            results.append(f.result())

    # Сортируем обратно по входному порядку.
    order = {r.get("website"): i for i, r in enumerate(records)}
    results.sort(key=lambda r: order.get(r.get("website"), 999))

    out_df = pd.DataFrame(results)
    out_df.to_csv(args.output, index=False, encoding="utf-8-sig")

    # Сводка.
    total = len(results)
    with_email = sum(1 for r in results if r.get("email"))
    with_pers = sum(1 for r in results if r.get("personalization"))
    by_status = {s: sum(1 for r in results if r.get("status") == s) for s in status_mod.ALL}

    logger.info(f"Done. Saved: {args.output}")
    logger.info(f"  total: {total}, with_email: {with_email}, with_personalization: {with_pers}")
    logger.info(f"  by status: {by_status}")

    print()
    print(f"✅ Saved: {args.output}")
    print(f"   total: {total}, with_email: {with_email}, with_pers: {with_pers}")
    print(f"   by status: {by_status}")


if __name__ == "__main__":
    main()
