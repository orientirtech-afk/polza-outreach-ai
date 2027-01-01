"""
Автоматическая верификация golden-корпуса (Phase 1/2).

Ручная проверка заменена цепочкой инструментов:
1. `scraper.crawl_site_with_status` — discovery-краул (cache/raw);
2. `extractor.extract_contacts` — email по факту сайта;
3. `llm.analyze_company` — черновик эталона (extractor-модель);
4. `llm.judge_facts` — второй проход (judge-модель): факты поддерживаются
   текстом? `verified: true` только при supported + email найден.

Запись с `verified: true` помечается `source: auto:<model>+<judge>`.
Неподтверждённые остаются `verified: false` с `auto_note`.

Запуск (из корня проекта):
    python golden/verify_auto.py [--limit 20] [--model qwen4-35b-a3b-stq]
                                  [--judge mistral-5-nano]
                                  [--skip-unavailable]
                                  [--in golden/corpus.jsonl] [--out golden/corpus.jsonl]
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import cache
import llm
from extractor import extract_contacts
from scraper import crawl_site_with_status, get_domain


def load_corpus(path: Path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_corpus(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def verify_record(record: dict, model: str, judge: str) -> dict:
    """Верифицировать одну запись. Возвращает обновлённую запись."""
    website = record.get("website", "")
    rec = json.loads(json.dumps(record))  # shallow-ish copy via JSON

    text = cache.load(cache.raw_key(website), namespace="raw")
    if isinstance(text, dict):
        text = text.get("text")
    if not text:
        text, status = crawl_site_with_status(website)
        if text:
            cache.save(cache.raw_key(website), {"text": text}, namespace="raw")
        else:
            rec["verified"] = False
            rec["auto_note"] = f"crawl: {status}"
            return rec

    contacts = extract_contacts(text, hint_domain=get_domain(website))
    # Email — только найденный на сайте. Seed-email из expected НЕ
    # используем: неподтверждённая почта — галлюцинация (сверка 01.01:
    # croc.ru прошёл с seed-email, которого нет в тексте сайта).
    email = contacts.get("email")

    llm.MODEL = model
    analysis = llm.analyze_company(text)
    analysis.pop("_status", None)

    llm.MODEL = judge
    verdict = llm.judge_facts(text, analysis)

    expected = rec.setdefault("expected", {})
    expected.update({
        "email": email,
        "mx_valid": bool(contacts.get("mx_valid")),
        "industry": analysis.get("industry"),
        "products": analysis.get("products") or [],
        "markets": analysis.get("markets") or [],
        "decision_maker_name": analysis.get("decision_maker_name"),
        "decision_maker_position": analysis.get("decision_maker_position"),
        "personalization": analysis.get("personalization"),
    })
    rec["source"] = f"auto:{model}+{judge}"
    if verdict.get("supported") and email and analysis.get("industry"):
        rec["verified"] = True
        rec.pop("auto_note", None)
    else:
        rec["verified"] = False
        rec["auto_note"] = "; ".join(verdict.get("issues") or ["not supported"])
        if not email:
            rec["auto_note"] = (rec["auto_note"]
                                + "; email not found on site (seed email not accepted)"
                                ).strip("; ")
    return rec


def _has_raw_text(record: dict) -> bool:
    """Есть ли уже сохранённый raw-текст сайта в кэше."""
    t = cache.load(cache.raw_key(record.get("website", "")), namespace="raw")
    if isinstance(t, dict):
        t = t.get("text")
    return bool(t)


def select_indexes(rows: list[dict], force: bool = False,
                   skip_unavailable: bool = False, limit: int = 0) -> list[int]:
    """Индексы записей для верификации.

    `skip_unavailable` — пропустить записи, которые уже провалились на
    крауле (`auto_note` начинается с `crawl:`) и не имеют raw-кэша:
    не тратим время на повторный обход мёртвых сайтов.
    """
    indexes = [i for i, r in enumerate(rows) if force or not r.get("verified")]
    if skip_unavailable:
        indexes = [i for i in indexes
                   if not (str(rows[i].get("auto_note", "")).startswith("crawl:")
                           and not _has_raw_text(rows[i]))]
    if limit:
        indexes = indexes[: limit]
    return indexes


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-verify golden corpus")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--force", action="store_true",
                        help="re-verify records that are already verified")
    parser.add_argument("--skip-unavailable", action="store_true",
                        help="skip records whose crawl already failed and "
                             "which have no raw cache text (no re-crawl)")
    parser.add_argument("--model", default="qwen4-35b-a3b-stq")
    parser.add_argument("--judge", default="mistral-5-nano")
    parser.add_argument("--in", dest="inp", default=str(Path(__file__).parent / "corpus.jsonl"))
    parser.add_argument("--out", default=str(Path(__file__).parent / "corpus.jsonl"))
    args = parser.parse_args()

    rows = load_corpus(Path(args.inp))
    indexes = select_indexes(rows, force=args.force,
                             skip_unavailable=args.skip_unavailable,
                             limit=args.limit)
    print(f"Verifying {len(indexes)} records with {args.model} + judge {args.judge}...")
    out_path = Path(args.out)
    for n, i in enumerate(indexes, 1):
        updated = verify_record(rows[i], args.model, args.judge)
        # Сохраняем после каждой записи: прерывание не теряет прогресс.
        rows[i] = updated
        write_corpus(out_path, rows)
        print(f"  [{n}/{len(indexes)}] {rows[i].get('website')}: "
              f"verified={updated.get('verified')} "
              f"{updated.get('auto_note', '')}", flush=True)
    verified = sum(1 for r in rows if r.get("verified"))
    print(f"Done: {verified}/{len(rows)} verified -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
