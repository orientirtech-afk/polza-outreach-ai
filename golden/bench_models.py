# -*- coding: utf-8 -*-
"""Бенчмарк моделей на golden-корпусе (Phase 2).

Внешний цикл — модели, внутренний — записи (один swap на этап, ROLES.md):
сначала все записи через extractor каждого кандидата, потом один judge-
проход по всем анализам (judge фиксирован — ROLE_MODELS["judge"]).

Метрики на (модель, запись):
- status: ok / refused / bad_json / llm_empty (llm.analyze_company);
- fields_filled: ответ непустой. Ловушка: провал pydantic-валидации даёт
  empty_result(), но статус остаётся "ok" — смотрим на поля, а не только
  на статус;
- time_sec: первый запрос этапа включает загрузку модели в VRAM
  (swap 3–16 с) — в агрегате даём и median, и mean;
- judge: supported + число issues (только для status=ok).

Агрегат на модель: ok%, filled%, refused%, bad_json%, median/mean time,
judge-support% (по ok-записям), средний счёт issues.

Результат: output/bench_extractors_<ts>.json (raw + агрегат) и .md
(таблица). JSON дописывается после каждого этапа модели — частичный
прогон сохраняется.

Запуск (из корня проекта, .venv):
  python golden/bench_models.py --models qwen4-35b-a3b-stq,gemma-4-26b-a4b-it
  python golden/bench_models.py --limit 12          # быстрый первый проход
"""

import argparse
import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cache
import llm
from config import ROLE_MODELS

logger = logging.getLogger("bench")

# Кандидаты роли extractor (снимок :8080 от 01.01, 17 моделей).
# Отсеяны сразу: vision-варианты (не та модальность), coder393
# (кодинг), nvfp4/3bpw (квант-варианты базовых — второй проход),
# uncensored (гипотеза по ROLES.md — fallback, не основа; отдельный
# замер), gemma-4-12b-it (младший брат 26b — если 26b не взлетит).
DEFAULT_MODELS = [
    "qwen4-35b-a3b-stq",        # базис: текущий production extractor
    "qwen4-35b-a3b",            # базовая без STQ
    "qwen3.8-flash-next",
    "agent-venus-35b",
    "gemma-4-26b-a4b-it",
    "inkling-2-mini",
    "muse-glimmer-1.5-unbound",
    "mistral-5-nano",           # референс-пол: та же модель, что judge
]

CORPUS = Path(__file__).resolve().parent / "corpus.jsonl"
OUT_DIR = Path(__file__).resolve().parent.parent / "output"


def load_bench_records(limit: int | None = None) -> list[dict]:
    """Записи корпуса с готовым raw-текстом (краулер не трогаем)."""
    rows = [json.loads(l) for l in CORPUS.open(encoding="utf-8")]
    records = []
    for r in rows:
        website = r.get("website", "")
        if not website:
            continue
        text = cache.load(cache.raw_key(website), namespace="raw")
        if isinstance(text, dict):
            text = text.get("text")
        if not text:
            continue  # нет кэша — вне бенча (дед-сайты и т.п.)
        records.append({"website": website, "company": r.get("company"),
                        "text": text})
        if limit and len(records) >= limit:
            break
    return records


def fields_filled(analysis: dict) -> bool:
    """Ответ непустой (ловушка empty_result при статусе "ok")."""
    if not isinstance(analysis, dict):
        return False
    return bool(
        analysis.get("company_summary")
        or analysis.get("industry")
        or analysis.get("products")
        or analysis.get("markets")
        or analysis.get("personalization")
        or analysis.get("decision_maker_name")
    )


def ping_model(model: str, timeout: float = 180.0) -> tuple[bool, str]:
    """Доступен ли модель :8080 (короткий запрос без json-режима).

    Без этого этапа недоступная модель съела бы 5 ретраев × 10 с на
    каждой записи. Ошибка/таймаут = модель не годится в этом прогоне.
    """
    try:
        resp = llm.client.with_options(timeout=timeout).chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Ответь одним словом: ок"}],
            max_tokens=5,
            temperature=0,
        )
        content = (resp.choices[0].message.content or "").strip()
        return True, content[:50]
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


def bench_model(model: str, records: list[dict]) -> list[dict]:
    """Этап extractor: все записи через одну модель (один swap)."""
    results = []
    for i, rec in enumerate(records, 1):
        t0 = time.time()
        analysis = llm.analyze_company(rec["text"], model=model)
        elapsed = time.time() - t0
        analysis = dict(analysis)  # копия: _status дальше не нужен в corpus
        status = analysis.pop("_status", "?")
        results.append({
            "website": rec["website"],
            "company": rec["company"],
            "status": status,
            "fields_filled": fields_filled(analysis),
            "time_sec": round(elapsed, 1),
            "analysis": analysis,
        })
        print(f"  [{i}/{len(records)}] {rec['website']}: status={status} "
              f"filled={results[-1]['fields_filled']} {elapsed:.0f}с",
              flush=True)
    return results


def judge_model_results(model: str, records_results: list[dict],
                        records_by_site: dict[str, dict], judge: str) -> None:
    """Judge-проход по анализам одной extractor-модели (in-place)."""
    for i, res in enumerate(records_results, 1):
        text = records_by_site[res["website"]]["text"]
        verdict = llm.judge_facts(text, res["analysis"], model=judge)
        res["judge_supported"] = verdict.get("supported")
        res["judge_issues"] = verdict.get("issues", [])
        print(f"  judge [{i}/{len(records_results)}] {res['website']}: "
              f"supported={res['judge_supported']} "
              f"issues={len(res['judge_issues'])}", flush=True)


def aggregate(model_results: list[dict], results: list[dict]) -> dict:
    """Агрегат по одной extractor-модели."""
    ok = [r for r in results if r["status"] == "ok"]
    filled = [r for r in results if r["fields_filled"]]
    times = sorted(r["time_sec"] for r in results)
    n = len(results)
    agg = {
        "model": model_results["model"],
        "records": n,
        "ok": len(ok),
        "ok_pct": round(100 * len(ok) / n, 1) if n else 0,
        "filled": len(filled),
        "filled_pct": round(100 * len(filled) / n, 1) if n else 0,
        "refused": sum(1 for r in results if r["status"] == "refused"),
        "bad_json": sum(1 for r in results if r["status"] == "bad_json"),
        "llm_empty": sum(1 for r in results if r["status"] == "llm_empty"),
        "time_median_sec": times[n // 2] if n else 0,
        "time_mean_sec": round(sum(times) / n, 1) if n else 0,
        "time_first_sec": results[0]["time_sec"] if results else 0,
    }
    judged = [r for r in results if "judge_supported" in r]
    if judged:
        sup = [r for r in judged if r["judge_supported"]]
        agg["judge_n"] = len(judged)
        agg["judge_supported_pct"] = round(100 * len(sup) / len(judged), 1)
        agg["judge_issues_mean"] = round(
            sum(len(r["judge_issues"]) for r in judged) / len(judged), 2)
    return agg


def write_outputs(out_dir: Path, ts: str, meta: dict, models: list[dict],
                  aggs: list[dict]) -> tuple[Path, Path]:
    json_path = out_dir / f"bench_extractors_{ts}.json"
    md_path = out_dir / f"bench_extractors_{ts}.md"
    payload = {"meta": meta, "aggregates": aggs, "models": models}
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                         encoding="utf-8")

    lines = [f"# Бенчмарк extractor — {meta['date']}", ""]
    lines.append(f"Judge: `{meta['judge']}` · записей: {meta['records']} · "
                 f"кандидатов: {len(meta['models'])}")
    lines.append("")
    cols = ("model", "ok_pct", "filled_pct", "refused", "bad_json",
            "time_median_sec", "time_mean_sec", "judge_supported_pct",
            "judge_issues_mean")
    lines.append("| " + " | ".join(cols) + " |")
    lines.append("|" + "---|" * len(cols))
    for a in aggs:
        lines.append("| " + " | ".join(str(a.get(c, "—")) for c in cols)
                   + " |")
    lines.append("")
    lines.append("Метрики: ok% = статус ok; filled% = поля непустые "
                 "(ловушка empty_result); median/mean time с (первый запрос "
                 "этапа = загрузка модели); judge_supported_pct — по ok-"
                 "записям.")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS),
                    help="список моделей через запятую")
    ap.add_argument("--limit", type=int, default=None,
                    help="первые N записей с raw-кэшем")
    ap.add_argument("--no-judge", action="store_true",
                    help="пропустить judge-проход (только JSON/время)")
    ap.add_argument("--out", default=str(OUT_DIR), help="папка результатов")
    args = ap.parse_args()

    logging.basicConfig(level=logging.WARNING)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    judge = ROLE_MODELS["judge"]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M")

    records = load_bench_records(args.limit)
    if not records:
        print("Нет записей с raw-кэшем — нечего бенчить.", file=sys.stderr)
        return 1
    records_by_site = {r["website"]: r for r in records}
    print(f"Записей в бенче: {len(records)} · judge: {judge} · "
          f"кандидатов: {len(models)}", flush=True)

    meta = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "judge": judge,
        "records": len(records),
        "models": models,
        "extractor_default": ROLE_MODELS["extractor"],
        "base_url": str(llm.client.base_url),
        "websites": [r["website"] for r in records],
    }

    all_results: dict[str, list[dict]] = {}
    aggs: list[dict] = []

    # Этап A: extractor по моделям (внешний цикл — swap на модель).
    for mi, model in enumerate(models, 1):
        print(f"\n=== [{mi}/{len(models)}] extractor: {model} ===",
              flush=True)
        ok_ping, ping_info = ping_model(model)
        if not ok_ping:
            print(f"  модель недоступна: {ping_info} — этап пропущен",
                  flush=True)
            aggs.append({"model": model, "records": 0, "skipped": ping_info})
            continue
        print(f"  ping: {ping_info}", flush=True)
        results = bench_model(model, records)
        all_results[model] = results
        aggs.append(aggregate({"model": model}, results))
        # Промежуточный сохранение: частичный прогон не теряем.
        write_outputs(out_dir, ts, meta,
                      [{"model": m, "results": r} for m, r in all_results.items()],
                      aggs)

    # Этап B: judge по анализам всех моделей (один swap на judge).
    if not args.no_judge:
        print(f"\n=== judge-проход: {judge} ===", flush=True)
        for model, results in all_results.items():
            print(f"  judge: {model}", flush=True)
            judge_model_results(model, results, records_by_site, judge)
            # Переагрегат с judge-метриками.
            aggs = [a if a["model"] != model else aggregate({"model": model},
                                                            results)
                    for a in aggs]
            write_outputs(out_dir, ts, meta,
                          [{"model": m, "results": r}
                           for m, r in all_results.items()],
                          aggs)

    json_path, md_path = write_outputs(
        out_dir, ts, meta,
        [{"model": m, "results": r} for m, r in all_results.items()], aggs)
    print(f"\nИТОГ: {json_path}\n      {md_path}", flush=True)
    for a in aggs:
        print(f"  {a['model']}: ok={a.get('ok_pct','—')}% "
              f"filled={a.get('filled_pct','—')}% "
              f"judge={a.get('judge_supported_pct','—')}% "
              f"t_med={a.get('time_median_sec','—')}с", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
