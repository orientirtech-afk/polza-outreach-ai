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

## 2. Текущее состояние (снимок, 01.01)

- Исходный проект: 50 seed-компаний, модули сбора/скрапинга/анализа/
  писем, 21 тест — passed. См. `docs/DONE.md`.
- Измерено: Task2 — 24/50 personalization, 21 `site unavailable`;
  `.venv` сломан (Python 3.12 пропал), тесты через uv.
- Локально: `:8080`, 17 моделей, GLM убрана. Smoke HNC + тест всех
  моделей на один вопрос — в `docs/DONE.md`.
- Следующее: Phase 1 — `.venv`, статусы, разделение кэша, discovery,
  golden-корпус. См. `docs/TODO.md`.

## 3. Definition of done (v1)

- Fixed corpus 100% processed with explicit statuses.
- ≥90% factual fields supported by source.
- ≥80% evidence-backed personalized companies.
- ≥95% valid structured outputs.
- Every letter passes language/word/placeholder checks.
- No silent fallback; quality/latency/refusal measured.
- One-command rerun + tests.
- Export/send result, not only CSV.

## 4. Immediate next steps

1. Пересоздать `.venv`, 21 тест из него.
2. Статусы + разделение кэша (raw / llm).
3. Sitemap/link discovery + JS-fallback.
4. Golden-корпус 20–50 сайтов.
5. Бенчмарк моделей по ролям на корпусе, затем роутер.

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
