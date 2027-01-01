# Golden-корпус (Phase 1)

Фиксированная выборка компаний с вручную проверенными эталонами.
Без него A/B моделей — «мне кажется, лучше»: сравнивать не с чем.

## Файлы

- `corpus.jsonl` — одна запись на строку:
  `company`, `website`, `expected` (email, mx_valid, industry, products,
  markets, decision_maker_name/position, personalization), `source`,
  `verified`.
- `build_golden.py` — генератор черновика из `output/task1_companies.csv`
  (+ `output/task2_personalized.csv`, если есть).

## Как пользоваться

Ручная проверка эталонов убрана (решение владельца 01.01): верификация —
автоматическая цепочка, человек только выборочно.

1. `python golden/build_golden.py [--limit 20]` — черновик, все записи
   `verified: false`.
2. `python golden/verify_auto.py [--limit 20]` — для каждой записи:
   discovery-краул (`scraper`) → `extract_contacts` → `llm.analyze_company`
   (extractor, по умолчанию `qwen4-35b-a3b-stq`) → `llm.judge_facts`
   (judge, по умолчанию `mistral-5-nano`). `verified: true` только если
   judge подтвердил факты по тексту + email найден; иначе `verified: false`
   + `auto_note` с проблемами.
3. Контроль: владелец выборочно (10%) открывает сайты с `verified: true`
   и сверяет `expected`. Расхождение — поправить запись и, если нужен
   другой порог строгости judge, пере-верить `--limit` по тем же сайтам.
4. Цель v1: 20–50 записей с `verified: true`.

## Что измеряется на корпусе (Phase 2)

Прогон пайплайна на корпусе и сравнение с эталонами:

- доля валидных structured outputs (≥95%);
- доля фактов с подтверждением (≥90% — industry/products/markets/email);
- доля evidence-backed personalization (≥80%);
- refusal rate (статус `refused` из `status.py`);
- время прогона.

## Правила

- Черновик из Task2 — не эталон: Task2 делался на GLM, 21/50 было
  `site unavailable`. Запись `verified: true` только после ручной проверки.
- Сайт поменял контент — эталон пересматривается, `verified` сбрасывается.
- Новые компании добавляются только через `build_golden.py` или вручную
  по той же форме.
