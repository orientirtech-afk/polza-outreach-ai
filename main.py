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
    python main.py --input task1_companies.csv --output output/task2_personalized_final.csv --substitute

Если входной файл уже содержит колонку email — используем её,
но всё равно проверяем MX. Если колонки нет — ищем email на сайте.
Флаг --no-emails пропускает генерацию цепочки писем (для скорости / когда нужна только персонализация).
Флаг --substitute заменяет {{персонализация}} в телах писем на реальное значение.
"""

import argparse
import csv
import os
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
from tqdm import tqdm

import cache
from config import OUTPUT_DIR, MAX_WORKERS
from scraper import crawl_site, get_domain
from extractor import extract_contacts, check_mx
from llm import analyze_company, analyze_company_with_search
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

    if not website and not name:
        return {**row, "error": "no website and no company name"}

    cache_key = f"main_{website or name}_{'emails' if gen_emails else 'noemails'}"
    cached = cache.load(cache_key)
    if cached:
        return cached

    try:
        # 1. Скрапинг сайта.
        text = crawl_site(website) if website else ""

        # 2. Email-контакты (если сайт доступен).
        contacts = {"email": existing_email, "mx_valid": False, "emails_found": []}
        if text:
            if existing_email:
                mx = check_mx(existing_email)
                contacts = {"email": existing_email, "mx_valid": mx, "emails_found": []}
            else:
                contacts = extract_contacts(text, hint_domain=get_domain(website))

        # 3. LLM-анализ.
        # Если сайт отпарсился — обычный LLM-анализ по тексту.
        # Если сайт пустой (JS/anti-bot) — fallback на web-search по имени компании.
        used_search = False
        if text:
            ai = analyze_company(text)
            llm_source = "site_text"
        else:
            logger.info(f"[{name}] Site unavailable, falling back to web-search")
            ai = analyze_company_with_search(name, website)
            llm_source = "web_search"
            used_search = True

        # 4. Email-цепочка.
        emails = {}
        if gen_emails:
            company_for_outreach = {
                "company": name,
                "website": website,
                **ai,
            }
            emails = generate_sequence(company_for_outreach)

        # 5. Склейка результата.
        result = {
            "company": name,
            "website": website,
            "email": contacts.get("email") or existing_email,
            "mx_valid": bool(contacts.get("mx_valid")),
            "industry": ai.get("industry"),
            "products": ", ".join(ai.get("products") or []),
            "markets": ", ".join(ai.get("markets") or []),
            "decision_maker_name": ai.get("decision_maker_name"),
            "decision_maker_position": ai.get("decision_maker_position"),
            "personalization": ai.get("personalization"),
            "confidence": ai.get("confidence"),
            "llm_source": llm_source,
            "sources": "; ".join(ai.get("sources") or []) if used_search else "",
        }

        if not result["personalization"] and not used_search:
            result["error"] = "llm returned empty"
        elif not result["personalization"] and used_search:
            result["error"] = "web_search empty"

        if gen_emails:
            for n in ("email_1", "email_2", "email_3"):
                block = emails.get(n, {}) or {}
                result[f"{n}_subject"] = block.get("subject", "")
                result[f"{n}_body"] = block.get("body", "")

        cache.save(cache_key, result)
        return result

    except Exception as e:
        logger.exception(f"Error processing {name} ({website}): {e}")
        return {**row, "error": str(e)}


# =========================
# SUBSTITUTE HELPER
# =========================


def substitute_placeholder(df: pd.DataFrame) -> pd.DataFrame:
    """Заменяет {{персонализация}} в телах писем на реальное значение."""
    placeholder = "{{персонализация}}"
    for col in ["email_1_body", "email_2_body", "email_3_body"]:
        if col not in df.columns:
            continue
        df[col] = df.apply(
            lambda r: r[col].replace(placeholder, str(r["personalization"]))
            if pd.notna(r[col]) and pd.notna(r["personalization"])
            else r[col],
            axis=1,
        )
    return df


# =========================
# MAIN
# =========================


def main():
    parser = argparse.ArgumentParser(description="Polza Outreach AI — main pipeline")
    parser.add_argument("--input", "-i", required=True, help="path to input CSV")
    parser.add_argument("--output", "-o", required=True, help="path to output CSV")
    parser.add_argument("--no-emails", action="store_true", help="skip email sequence generation")
    parser.add_argument(
        "--substitute",
        action="store_true",
        help="substitute {{персонализация}} placeholder with actual personalization in email bodies",
    )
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

    # Подстановка персонализации в тело писем.
    if args.substitute:
        out_df = substitute_placeholder(out_df)
        logger.info("Personalization substituted in email bodies (placeholder replaced).")

    out_df.to_csv(args.output, index=False, encoding="utf-8-sig")

    # Сводка.
    total = len(results)
    with_email = sum(1 for r in results if r.get("email"))
    with_pers = sum(1 for r in results if r.get("personalization"))
    errors = sum(1 for r in results if r.get("error"))
    via_search = sum(1 for r in results if r.get("llm_source") == "web_search")

    logger.info(f"Done. Saved: {args.output}")
    logger.info(f"  total: {total}, with_email: {with_email}, with_personalization: {with_pers}, errors: {errors}")
    logger.info(f"  via web_search: {via_search}, via site_text: {total - via_search - errors}")

    print()
    print(f"✅ Saved: {args.output}")
    print(f"   total: {total}, with_email: {with_email}, with_pers: {with_pers}, errors: {errors}")
    print(f"   via web_search: {via_search}, via site_text: {total - via_search - errors}")
    if args.substitute:
        print("   placeholder {{персонализация}} replaced with actual values")


if __name__ == "__main__":
    main()
