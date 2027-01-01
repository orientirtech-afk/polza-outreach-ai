"""
Сборка финального CSV из кэша.

Если collect_base.py был прерван — этот скрипт соберёт всё, что успело
сохраниться в cache/, в один CSV. Полезно при работе в окружениях с
жёстким timeout-ом.

Запуск:
    python export_from_cache.py
"""

import csv
import json
import os
from pathlib import Path

from config import CACHE_DIR, OUTPUT_DIR
from collect_base import SEED_COMPANIES

# =========================
# EXPORT TASK 1
# =========================


def export_task1():
    """Собирает task1_companies.csv из кэша collect_base."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    results = []
    for name, website in SEED_COMPANIES:
        cached = _load_cache(f"seed_{website}")
        if cached:
            results.append(cached)
        else:
            # Если кэша нет — пишем заглушку.
            results.append({
                "company": name,
                "website": website,
                "email": "",
                "mx_valid": False,
                "contact_name": "",
                "contact_position": "",
                "needs_manual_check": True,
                "note": "no cache (script was interrupted)",
            })

    output_path = f"{OUTPUT_DIR}/task1_companies.csv"
    with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "company", "website", "email", "mx_valid",
            "contact_name", "contact_position",
            "needs_manual_check", "note",
        ])
        writer.writeheader()
        writer.writerows(results)

    total = len(results)
    with_email = sum(1 for r in results if r.get("email"))
    mx_ok = sum(1 for r in results if r.get("mx_valid"))
    need_check = sum(1 for r in results if r.get("needs_manual_check"))

    print(f"✅ Saved: {output_path}")
    print(f"   total: {total}, with email: {with_email}, mx ok: {mx_ok}, need check: {need_check}")


# =========================
# EXPORT TASK 4
# =========================


def export_task4():
    """Собирает task4_verified.csv из кэша verify (skip_llm + llm)."""
    import pandas as pd
    from verify_mismatches import verify_company

    # Прочитать исходный CSV.
    df = pd.read_csv("task4_input.csv")
    records = df.to_dict("records")

    # Для каждой строки — взять свежий результат из кэша (если есть).
    results = []
    for r in records:
        # Сначала пробуем llm-кэш, потом no-llm.
        for skip_llm in (False, True):
            cache_key = f"verify_{r.get('website')}_{r.get('email')}_{'no_llm' if skip_llm else 'llm'}"
            cached = _load_cache(cache_key)
            if cached:
                results.append(cached)
                break
        else:
            # Если нет кэша — берём «сырой» детект без парсинга.
            results.append({
                "company": r.get("company"),
                "original_email": r.get("email"),
                "original_website": r.get("website"),
                "domain_mismatch": False,
                "email_corrected": False,
                "corrected_email": "",
                "mx_valid": False,
                "industry": "",
                "decision_maker_name": "",
                "decision_maker_position": "",
                "personalization": "",
                "note": "no cache",
            })

    out_df = pd.DataFrame(results)
    output_path = f"{OUTPUT_DIR}/task4_verified.csv"
    out_df.to_csv(output_path, index=False, encoding="utf-8-sig")

    total = len(results)
    mismatch = sum(1 for r in results if r.get("domain_mismatch"))
    corrected = sum(1 for r in results if r.get("email_corrected"))
    with_pers = sum(1 for r in results if r.get("personalization"))

    print(f"✅ Saved: {output_path}")
    print(f"   total: {total}, mismatches: {mismatch}, corrected: {corrected}, with_pers: {with_pers}")


# =========================
# HELPER
# =========================


def _load_cache(key: str):
    """Загрузка из кэша по ключу (без хэширования — это уже ключ)."""
    import hashlib
    from cache import CACHE_DIR
    h = hashlib.md5(key.encode("utf-8")).hexdigest()
    # Phase 1: кэш разделён на cache/raw и cache/llm; плоский — legacy.
    for path in (Path(CACHE_DIR) / "raw" / f"{h}.json",
                 Path(CACHE_DIR) / "llm" / f"{h}.json",
                 Path(CACHE_DIR) / f"{h}.json"):
        if path.exists():
            break
    else:
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


# =========================
# MAIN
# =========================


if __name__ == "__main__":
    print("=== Export Task 1 ===")
    export_task1()
    print()
    print("=== Export Task 4 ===")
    export_task4()
