# Polza Outreach AI — рабочий план (индекс)

> Каноническая память проекта. Подробности — в `docs/`:
> **«сделано» → `docs/DONE.md`**, **«что делать» → `docs/TODO.md`**,
> **«кто и как работает» → `docs/ROLES.md`**.
> Факты разделены на измеренные и решения. После каждой вехи —
> обновить `DONE.md` + галочку в `TODO.md` + снимок ниже.
> Протокол для всех проектов — `docs/ROLES.md` § «Протокол для всех проектов».

## 1. Видение

Сделать из тестового outreach-проекта законченный B2B-инструмент на
локальных LLM-моделях OpenCode v2 / server `:8080`:

- пайплайн сам обрабатывает компании и сайты, контакты и персонализацию;
- **GLM убрана** (решение владельца 01.01): локальная модель основная,
  без 429 и зависимости от чужого лимита; внешний провайдер — только
  опционально через единый provider, по команде;
- модель выбирается по задаче, а не одна модель на весь проект;
- vision используется там, где реально помогает: JS-сайты, скриншоты,
  верстка, контакты и visual QA (второй слой после Playwright);
- uncensored-модели — возможность снизить число refusals, а не замена
  quality-контролю;
- MCP/инструменты подключаются по необходимости, не ради моды;
- проект должен доводить результат до отправки и обратной связи,
  а не заканчиваться CSV.

## 1a. Решения (после обсуждения, 01.01)

- OpenCode v2 Desktop: клиентский контекст 131072, compaction настроен.
  Поправка: compaction ≠ внешняя память. Состояние — в файлах
  (этот индекс + `docs/`, `cache/raw/` + `cache/llm/`, `output/run_*.json`).
  Серверный ctx у части моделей больше (Qwen4 163840, Gemma-26B 262144) —
  клиент до потолка не дотянет.
- Vision есть не у всех 17: dynamic у Qwen4-STQ/uncensored-vision,
  Agent-Venus (все три), Muse Glimmer vision-вариантов, Gemma-4-26B,
  Mistral-5, Qwen3.8 (единственная с видео). Нет vision у Qwen4 base,
  Gemma-4-12B, Muse text-вариантов, Inkling.
  Поправка: vision-модель не рендерит JS сама — нужен Playwright
  (скриншот/DOM) + vision-QA.
- Uncensored: возможность снизить refusals, не гарантия. Эффект на отказы
  не измерен (проверено только «Привет»); LoRA rank 2, только часть
  проекций. Нужны refusal-detection + judge/валидация.
- MCP: инструменты по задаче (browser/Playwright, filesystem), не
  доменная логика и не замена кэшу/тестам.
- Локально бесплатно = бесплатно в деньгах, не во времени: одна модель
  в VRAM, swap 3–16 с, `--reasoning-effort high` жжёт токены на простых
  задачах. Группировать batch по модели, concurrency 1–2, бюджет
  reasoning/max_tokens — по роли (`docs/ROLES.md`).
- Порядок: сначала **Phase 1 — надёжность** (статусы, кэш, sitemap/JS,
  схемы), потом роутер моделей. Без Phase 1 сравнивать модели
  некорректно: сейчас 21/50 — `site unavailable`, вход пустой.
- Git: репозиторий инициализирован 01.01 (ветка `main`); remote/GitHub —
  по команде владельца. Коммит после каждой вехи.
- 01.01 (после верификации 31/50): 12 `site_unavailable` сайтов остаются
  в корпусе с явным статусом (решение владельца) — DoD «100% обработано»
  выполнено; пригодных эталонов 31/50.
- 02.01 (решение владельца): пул кандидатов на `:8080` сужен до 9
  моделей — `qwen4-35b-a3b-stq`, `qwen4-35b-a3b-uncensored-vision`,
  `agent-venus-35b-uncensored`, `muse-glimmer-1.5-unbound-3bpw-vision`,
  `muse-glimmer-1.5-coder393-efficientthink`, `inkling-2-mini`,
  `gemma-4-26b-a4b-it`, `mistral-5-nano`, `qwen3.8-flash-next`.
  Основная рабочая модель = **`agent-venus-35b-uncensored`**
  (extractor/writer), судья = **`mistral-5-nano`**. Конфиг:
  `config.MODEL` + `.env` обновлены; `qwen4-35b-a3b-stq` —
  fallback-кандидат в пуле. Бенчмарк новой пары (02.01, 38 записей,
  judge mistral-5-nano): **filled 100%, judge-supported 71.1%,
  issues 0.34, медиана 5.5 с** — подтверждён, лучше qwen4-stq
  (97.4% / 44.7% / 0.97 / 4.5 с). Результаты —
  `output/bench_extractors_20270102_1513.*`.

## 2. Текущее состояние (снимок, 01.01, после краулер-фикса, ре-экстракции и Phase 2.1)

- Golden-корпус 50 записей. Баланс: **16 verified · 22 отклонено · 12
  `site_unavailable`**. Честное состояние: «verified» = строгий судья +
  email, найденный на сайте (seed-fallback убран).
- Фикс краулера (раунд 2) 01.01 (см. DONE): ярусный приоритет страниц
  (contact > about > rest), сбор email со всех страниц + резервированный
  блок контактов, `clean_html` резервирует место под email, детерминированный
  дедуп. Sanity: восстановлены pecom/fbk/moysklad/i-media/carrotquest;
  kamaz — публичного email статически нет (37 страниц). 74 теста.
- Ре-экстракция 13 записей 01.01 (см. DONE): **5 восстановлены**
  (mindbox, sollers-auto, pixonic, pecom, i-media) → 16/50; 8 остались —
  судья поймал переинтерпретации экстрактора (не краулер).
- Phase 1 вехи закрыты (детали — `docs/DONE.md`): `.venv` 3.11.9, статусы
  краула, кэш raw/llm, discovery (robots→sitemap→links), JS-fallback
  (Playwright, главная первой, легитимные редиректы), обход 22
  site_unavailable — восстановлено 10/22, `verify_auto.py`
  (экстрактор `qwen4-35b-a3b-stq`, судья `mistral-5-nano`), 74 теста.
- Сверка 10% verified человеком сделана 01.01: из 3 записей 1 чистая;
  croc.ru сброшен (seed-email не подтверждён), tochka.com — персонализация
  исправлена и перепроверена. Судья усилен (субъект), email-policy: только
  найденный на сайте.
- Речекер судьи 01.01 (см. DONE): из 30 verified чистых 8; 19 списаны за
  seed-email + 3 за искажённую персонализацию. Починка 01.01: 3
  восстановлены → 11/50 verified; затем краулер-фикс + ре-экстракция →
  16/50.
- Локально: `:8080`, GLM убрана. Продакшн-пара (решение владельца
  02.01): extractor/writer `agent-venus-35b-uncensored` + judge
  `mistral-5-nano`; пул кандидатов сужен до 9 моделей (см. §1a).
  Бенчмарк новой пары (02.01): filled 100%, judge 71.1% — см. §1a и
  `docs/DONE.md`.
- Git: remote GitHub, последний коммит — см. `docs/DONE.md`.
- Дальше: Phase 2 продолжается. Бенчмарк 02.01 (полный, 38 записей):
  продакшн-модель `agent-venus-35b-uncensored` — **filled 100%,
  judge-supported 71.1%, issues 0.34, медиана 5.5 с** — по цифрам
  бьёт qwen4-stq (97.4% / 44.7% / 0.97 / 4.5 с) по заполненности и
  фактуальности; qwen4-stq остаётся fallback-кандидатом.
  Гипотезу о снижении refusals uncensored не подтвердил
  (refusals 0 там и там) — прирост даёт фактуальность.
  Далее — refusal-detection, JSON-режим (grammar), reasoning по ролям,
  writer-бенчмарк. См. `docs/TODO.md`.

## 3. Definition of done (v1)

- Fixed corpus 100% processed with explicit statuses.
- ≥90% factual fields supported by source.
- ≥80% evidence-backed personalized companies.
- ≥95% valid structured outputs.
- Every letter passes language/word/placeholder checks.
- No silent fallback; quality/latency/refusal measured.
- One-command rerun + tests.
- Export/send result, not only CSV.

## 4. Immediate next steps (обновлено 02.01; подробности — `docs/TODO.md`)

1. Phase 2 (остаток): refusal-detection + роутер, JSON-режим через
   grammar, reasoning по ролям, writer-бенчмарк (5+5 писем глазами),
   manifest прогонов.
2. Phase 3 (продукт — «им может пользоваться каждый»): dynamic
   discovery вместо seed-списка, provenance контактов, human
   review/export, интеграция отправки, трекинг ответов + learning loop.
3. Корпус: расширение выборки и замена 12 мёртвых сайтов; цитатная
   экстракция (факт + цитата из текста) — против галлюцинаций
   экстрактора.

## 5. Work log

- 2027-01-01: initial code/data review; 21 tests passed; current output
  metrics measured.
- 2027-01-01: 17 local models checked via `/v1/models`.
- 2027-01-01: HNC smoke-test of 3 extract models + Qwen writer.
- 2027-01-01: GLM removed (owner decision). All-models comparison test
  analysed (`C:\Basalt\Сравнение моделей.txt`).
- 2027-01-01: memory split — `docs/DONE.md`, `docs/TODO.md`,
  `docs/ROLES.md`; `WORKPLAN.md` became index; git `main` initialised.
  Next: Phase 1 (see `docs/TODO.md`).
- 2027-01-01: Phase 1 done — 31/50 verified (JS-fallback +10 recovered,
  judge mistral-5-nano + extractor qwen4-35b-a3b-stq); owner decision:
  keep 12 dead sites as `site_unavailable`. Next: 10% human spot-check,
  then Phase 2 (router/benchmark).
- 2027-01-01: spot-check 10% (3 записи): croc.ru сброшен (seed-email не
  подтверждён), tochka.com персонализация исправлена + перепроверена →
  30/50 verified; judge prompt усилен (субъект), email-policy: только
  найденный на сайте; 66 passed. Phase 1 закрыта.
- 2027-01-01: речекер судьи по 30 verified → 22 списаны (19 seed-email,
  3 персонализация), чистых 8. Починка 19: 3 восстановлены
  (workle/molmash/yakov.partners), 13 unverified (7 — краулер не доскрэлил
  email-страницы, 6 — судья отклонил факты), 6 — заметки (нет почты /
  чужой домен). Честный базис: 11/50 verified.
- 2027-01-01: решение владельца «чинить краулер + ре-экстракция». Фикс
  краулера (f514039): ярусный приоритет contact>about>rest, сбор email со
  всего сайта + резервированный блок контактов, clean_html резервирует
  место под email, детерминированный дедуп; +2 теста (74 passed); sanity:
  восстановлены pecom/fbk/moysklad/i-media/carrotquest, kamaz — публичного
  email статически нет (37 страниц). Ре-экстракция 13 записей: 5
  восстановлены (mindbox, sollers-auto, pixonic, pecom, i-media) →
  **16/50 verified**; 8 остались — судья поймал переинтерпретации
  экстрактора (материал для Phase 2).
- 2027-01-01: решение владельца «начинаем Phase 2». П. 2.1: единый
  provider (`provider.py`), `config.ROLE_MODELS` (extractor/judge/writer,
  `.env`-переопределение), параметр `model=` в analyze/judge/writer,
  легаси Z.AI удалено, raw-кэш отсоединён от git; +8 тестов
  (`test_provider_roles.py`) — **82 passed**. Смена модели — правка
  конфига, не кода.
- 2027-01-01: бенчмарк экстракторов (частичный, по решению владельца
  остановлен на judge-проходе 2/8): этап A — 8 кандидатов × 38 записей,
  у всех 100% JSON-валид / 0 refusals; базис `qwen4-35b-a3b-stq`
  подтверждён (judge 44.7% vs 31.6% у базового qwen4; 4.5 с против
  64.4 с у mistral-5-nano). Пара сохраняется; результаты —
  `output/bench_extractors_20270101_1353.*`.
- 2027-01-02: решение владельца — пул на `:8080` сужен до 9 моделей;
  основная модель `agent-venus-35b-uncensored` (extractor/writer),
  судья `mistral-5-nano`. `config.MODEL` + `.env` + `.env.example`
  обновлены; `qwen4-35b-a3b-stq` — fallback-кандидат.
- 2027-01-02: бенчмарк `agent-venus-35b-uncensored` (judge
  mistral-5-nano, 38 записей, `output/bench_extractors_20270102_1513.*`):
  ok 100% / filled 100% / refusals 0 / bad_json 0; judge-supported
  **71.1%**, issues 0.34, медиана 5.5 с (mean 5.9, max 13).
  Сравнение с qwen4-stq на том же корпусе (97.4% / 44.7% / 0.97 / 4.5 с):
  прирост по заполненности +2.6 п.п. и фактуальности +26.4 п.п.
  судьи; цена — +1 с медианы. Решение владельца 02.01 подтверждено
  измерением; qwen4-stq — fallback-кандидат.
