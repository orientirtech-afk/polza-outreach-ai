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

1. `python golden/build_golden.py [--limit 20]` — черновик, все записи
   `verified: false`.
2. Владелец открывает сайт глазами и правит `expected`:
   - email — реально ли есть на сайте / угадан по шаблону;
   - industry/products/markets — факт сайта, не предположение;
   - decision_maker — только если имя/должность подтверждены;
   - personalization — одно предложение с конкретным фактом.
   Заполненная запись → `verified: true`.
3. Цель v1: 20–50 записей с `verified: true`.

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
