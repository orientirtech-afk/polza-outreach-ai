"""
Генератор golden-корпуса (Phase 1).

Собирает `golden/corpus.jsonl` из уже имеющихся результатов:
- `output/task1_companies.csv` — company, website, email, mx_valid;
- `output/task2_personalized.csv` — черновой анализ (industry, products,
  markets, decision_maker, personalization), если строка есть.

Черновик ≠ эталон: `verified: false` у всех записей, пока владелец не
проверил сайт глазами и не выставил `verified: true`. Пустые поля
industry/products/markets — владелец заполняет по факту сайта.

Запуск (из корня проекта):
    python golden/build_golden.py [--limit 20] [--out golden/corpus.jsonl]
"""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))


def _clean(value):
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def _split_list(value) -> list[str]:
    if not value:
        return []
    return [p.strip() for p in str(value).split(",") if p.strip()]


def build_records(task1_rows: list[dict], task2_by_website: dict) -> list[dict]:
    """Собрать записи корпуса из строк Task1 + опционально Task2."""
    records = []
    for row in task1_rows:
        website = _clean(row.get("website"))
        if not website:
            continue
        t2 = task2_by_website.get(website, {})
        records.append({
            "company": _clean(row.get("company")) or website,
            "website": website,
            "expected": {
                "email": _clean(row.get("email")),
                "mx_valid": str(row.get("mx_valid", "")).lower() == "true",
                "industry": _clean(t2.get("industry")),
                "products": _split_list(t2.get("products")),
                "markets": _split_list(t2.get("markets")),
                "decision_maker_name": _clean(t2.get("decision_maker_name")),
                "decision_maker_position": _clean(t2.get("decision_maker_position")),
                "personalization": _clean(t2.get("personalization")),
            },
            "source": "task1+task2 draft" if t2 else "task1",
            "verified": False,
        })
    return records


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main() -> int:
    parser = argparse.ArgumentParser(description="Build golden corpus draft")
    parser.add_argument("--limit", type=int, default=0, help="first N companies (0 = all)")
    parser.add_argument("--out", default=str(Path(__file__).parent / "corpus.jsonl"))
    args = parser.parse_args()

    task1 = _read_csv(ROOT / "output" / "task1_companies.csv")
    task2_rows = _read_csv(ROOT / "output" / "task2_personalized.csv")
    task2_by_website = {r["website"]: r for r in task2_rows if r.get("website")}

    records = build_records(task1, task2_by_website)
    if args.limit:
        records = records[: args.limit]

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Wrote {len(records)} records -> {out}")
    print("All records are DRAFTS (verified: false). Fill expected fields by hand.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
