# Polza Outreach AI

Пайплайн холодного B2B email-аутрича на **локальных LLM**: сайт компании →
краул → извлечение контактов и фактов → строгий судья-фактчекер →
цепочка из 3 писем с персонализацией.

Проект вырос из тестового задания Polza Agency и развивается как
законченный инструмент (`WORKPLAN.md` §1): цель — не «найти конкретные
почтовые ящики», а **настроить пайплайн, которым потом может
пользоваться каждый** — с измеренным качеством, явными статусами и
продуктовым слоем (Phase 3, впереди).

> Корпус из 50 компаний в `golden/corpus.jsonl` — это **измерительный
> инструмент** (golden set для контроля качества), а не самоцель.

---

## Как это работает

```
сайт компании
   │
   ▼
scraper.py ─── discovery: robots.txt → sitemap → ссылки
   │           ярусный приоритет страниц (контакты > о компании > остальное)
   │           JS-fallback (Playwright) — только если статика недоступна
   ▼
extractor.py ─ email: regex + [at]/[dot] + mailto, email-validator, MX
   │           приоритет same-domain, затем ceo > director > … > info
   ▼
llm.py ─────── analyze_company: факты компании (extractor-модель, temp 0)
   │           judge_facts: строгий судья — каждый факт против текста
   │           сайта, субъект персонализации, цифры/имена/даты
   ▼
outreach.py ── цепочка из 3 писем ≤120 слов, плейсхолдер {{персонализация}}
   │
   ▼
output/*.csv
```

**Контроль качества (суть проекта):**

- **Строгий судья** (`mistral-5-nano`): факты подтверждаются текстом
  сайта; субъект персонализации — компания, а не её клиенты; цифры/имена/даты
  без переинтерпретации. Отклонённое — не проходит.
- **Email-политика:** только адрес, найденный на сайте; seed-адреса
  отвергаются; чужой домен — явная заметка, а не «verified».
- **Никаких тихих фолбэков:** каждая запись получает явный статус
  (`verified` / отклонено + причина / `site_unavailable`).
- **Golden-корпус 50 записей:** 16 verified · 22 отклонено · 12 мёртвых
  сайтов (явные статусы). `golden/verify_auto.py` — автоматическая
  верификация, `golden/bench_models.py` — бенчмарк моделей.
- **82 автотеста** (`pytest tests/ -v`).
- **Продакшн-пара (решение владельца 02.01, подтверждено бенчмарком
  02.01):** extractor/writer `agent-venus-35b-uncensored` + judge
  `mistral-5-nano`. Бенчмарк `agent-venus-35b-uncensored` на 38
  записях: **filled 100%, judge-supported 71.1%, issues 0.34, медиана
  5.5 с** — против qwen4-stq (97.4% / 44.7% / 0.97 / 4.5 с, `output/
  bench_*`). qwen4-stq — fallback-кандидат; пул сужен до 9 моделей
  (см. `WORKPLAN.md` §1a).

## Текущий этап (02.01.2027)

- **Phase 1 — надёжность: закрыта.** Статусы краула, кэш raw/llm,
  discovery (robots→sitemap→links), JS-fallback, фикс покрытия email
  краулером (ярусный приоритет + блок контактов + резерв бюджета),
  честный базис 16/50 verified.
- **Phase 2 — модельная система: начата.** Единый provider
  (`provider.py`), модели по ролям через `.env` (смена модели — правка
  конфига, не кода), бенчмарк экстракторов (базис подтверждён).
  Осталось: refusal-detection, JSON-grammar, reasoning по ролям,
  writer-бенчмарк.
- **Phase 3 — продукт: впереди.** Dynamic discovery вместо seed-списка,
  provenance контактов, human review/export, интеграция отправки,
  трекинг ответов и learning loop.

Подробности: `WORKPLAN.md` (§2 — снимок состояния, §3 — Definition of
Done), `docs/DONE.md` (хроника сделанного), `docs/TODO.md` (что дальше),
`docs/ROLES.md` (роли моделей и протокол).

## Установка

Нужен локальный OpenAI-совместимый сервер (по умолчанию `:8080`) с
хотя бы одной моделью. Внешние провайдеры — опционально через тот же
конфиг (решение владельца).

```bash
git clone https://github.com/orientirtech-afk/polza-outreach-ai.git
cd polza-outreach-ai

python -m venv .venv
.venv\Scripts\activate        # Windows (на Unix: source .venv/bin/activate)
pip install -r requirements.txt

cp .env.example .env          # и подставить свои значения
```

Переменные окружения (`.env`):

| Переменная | Смысл | Дефолт |
|---|---|---|
| `LLM_BASE_URL` | OpenAI-совместимый сервер | `http://127.0.0.1:8080/v1` |
| `LLM_API_KEY` | ключ (локально — любой) | `local` |
| `LLM_MODEL` | общая модель по умолчанию | `qwen4-35b-a3b-stq` |
| `LLM_MODEL_EXTRACTOR` | роль «извлечение фактов» | `= LLM_MODEL` |
| `LLM_MODEL_JUDGE` | роль «судья-фактчекер» | `mistral-5-nano` |
| `LLM_MODEL_WRITER` | роль «писатель писем» | `= LLM_MODEL` |

## Запуск

```bash
# Персонализация + цепочка писем по CSV компаний
python main.py -i вход.csv -o выход.csv [--no-emails]

# Сбор базы из seed-списка (сайты → email + MX)
python collect_base.py

# Проверка чужой базы: домен email vs домен сайта + коррекция
python verify_mismatches.py -i task4_input.csv -o output/task4_verified.csv

# Верификация golden-корпуса (экстрактор + судья на каждой записи)
python golden/verify_auto.py

# Бенчмарк моделей на корпусе
python golden/bench_models.py --models qwen4-35b-a3b-stq --limit 12

# Тесты (82 шт.)
pytest tests/ -v
```

Кэш: `cache/raw/<md5(домен)>.json` (текст сайта) и `cache/llm/` —
повторный запуск не дёргает LLM и не ходит на сайт зря. Прерванный
прогон продолжает с кэша; `export_from_cache.py` собирает CSV из
сохранённого.

## Лимитации (честно)

1. **12 из 50 сайтов мёртвы** (`site_unavailable`) — явный статус, вне
   верификации; часть обходится JS-fallback, часть — нет.
2. **Судья — одна модель.** Человеческая сверка 10% сделана; для
   продакшена нужен ensemble/повторная сверка (TODO).
3. **Только MX-проверка**, без SMTP-верификации ящика.
4. **Нет интеграции отправки** — на выходе CSV (Phase 3: sending-сервис,
   прогрев, трекинг ответов).
5. **Локальный сервер:** одна модель в VRAM, swap 3–16 с между ролями;
   пайплайн сгруппирован по этапам (один swap на этап).
6. **Имена ЛПР** — regex-эвристика + LLM-извлечение из текста; не
   всегда находят имя, если оно и должность в разных местах.

## Структура

```
polza-outreach-ai/
├── WORKPLAN.md               # индекс: видение, снимок, DoD, work log
├── main.py                   # персонализация + письма по CSV
├── collect_base.py           # сбор базы из seed-списка
├── verify_mismatches.py      # проверка чужой базы
├── scraper.py                # краул (discovery, ярусный приоритет)
├── js_fetch.py               # JS-fallback (Playwright)
├── extractor.py              # email + MX
├── llm.py                    # анализ фактов + судья
├── outreach.py               # цепочка из 3 писем
├── provider.py               # единый OpenAI-клиент
├── config.py                 # настройки + ROLE_MODELS
├── cache.py                  # кэш raw/llm
├── schemas.py                # pydantic-схема анализа
├── golden/
│   ├── corpus.jsonl          # измерительный корпус (50 записей)
│   ├── verify_auto.py        # автоматическая верификация
│   └── bench_models.py       # бенчмарк моделей по ролям
├── tests/                    # 82 автотеста
├── docs/
│   ├── DONE.md               # хроника сделанного (факты, измерения)
│   ├── TODO.md               # что делать дальше
│   └── ROLES.md              # роли моделей и протокол
├── output/                   # CSV, бенчмарк-результаты
└── cache/                    # кэш (gitignored)
```

## Лицензия

Свободная — используйте как хотите.
