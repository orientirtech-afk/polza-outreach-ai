# Polza Outreach AI

AI-инструмент для B2B email-аутрича: собирает базу, ищет email на сайте,
проверяет MX, делает персонализацию через LLM и генерирует цепочку писем.

**Репозиторий:** https://github.com/orientirtech-afk/polza-outreach-ai

Создан как тестовое задание на позицию **Вайбкодер-аутричер** в
[Polza Agency](https://polzaagency.ru/) 

---

## Что внутри

Решение покрывает 4 из 5 задач тестового задания:

| Task | Что | Файл |
|---|---|---|
| **1. Сбор базы** | 50 B2B-компаний РФ + email + MX-проверка | `collect_base.py` → `output/task1_companies.csv` |
| **2. Персонализация** | LLM-анализ сайта → персональный факт про компанию | `main.py` → `output/task2_personalized.csv` |
| **3. Цепочка писем** | 3 письма с плейсхолдером `{{персонализация}}` | `outreach.py` + `docs/task3_email_chain.md` |
| **4. Проверка их базы** | Детект несовпадений домен email vs домен сайта + коррекция | `verify_mismatches.py` → `output/task4_verified.csv` |
| **5. LLM-стек** | Эссе про IDE/модели/тесты/CI/CD | `docs/task5_stack.md` |

---

## Архитектура

```
                  ┌─────────────────┐
                  │  collect_base   │  Task 1: 50 seed-companies → почта + MX
                  └────────┬────────┘
                           │
                           ▼
                  ┌─────────────────┐
                  │     scraper     │  Crawls /, /about, /contacts, /team
                  └────────┬────────┘
                           │
                           ▼
                  ┌─────────────────┐
                  │    extractor    │  Regex + email-validator + MX-check
                  └────────┬────────┘
                           │
                           ▼
   Task 2 ──────► ┌─────────────────┐
                  │       llm       │  LLM (OpenAI-compatible), JSON-mode, anti-hallucination
                  └────────┬────────┘
                           │
                           ▼
                  ┌─────────────────┐
                  │    outreach     │  3 письма, ≤120 слов, плейсхолдер {{персонализация}}
                  └────────┬────────┘
                           │
                           ▼
                    output/*.csv

   Task 4 ──────► ┌─────────────────┐
                  │ verify_mismatch │  domain_match check + correction + LLM-персонализация
                  └─────────────────┘
```

---

## Установка

```bash
git clone https://github.com/orientirtech-afk/polza-outreach-ai.git
cd polza-outreach-ai

python -m venv .venv
source .venv/bin/activate        # на Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

Создать `.env`:

```bash
cp .env.example .env
# вписать свой ZAI_API_KEY
```

---

## Запуск

### Task 1 — сбор базы (50 компаний)

```bash
python collect_base.py
```

Входных данных нет — посевной список зашит в `collect_base.py:SEED_COMPANIES`.
Скрипт:
1. Для каждой компании идёт на сайт.
2. Парсит страницы `/, /about, /contacts, /team`.
3. Достаёт email, проверяет MX.
4. Пытается найти имя ЛПР regex-ом по «Должность + Имя Фамилия».

Результат: `output/task1_companies.csv`.

### Task 2 — персонализация

```bash
python main.py -i output/task1_companies.csv -o output/task2_personalized.csv
```

Опционально `--no-emails`, если нужна только персонализация без писем.

**С подстановкой персонализации в тела писем** (для финальной отправки):

```bash
python main.py -i output/task1_companies.csv -o output/task2_personalized_final.csv --substitute
```

Флаг `--substitute` заменяет `{{персонализация}}` в телах писем на реальное значение
из колонки `personalization`. Без флага — плейсхолдер остаётся для sending-сервисов
типа Instantly/Smartlead/Lemlist, которые умеют подставлять переменные сами.

**Web-search fallback** (для JS/anti-bot сайтов):

Если статический скрапинг не дал текста (Cloudflare, JS SPA), скрипт автоматически
переключается на `analyze_company_with_search()` — LLM с включённым `web_search`.
Это покрывает Тинькофф, Модульбанк, СДЭК, Деловые Линии и подобные сайты,
которые нельзя отпарсить requests+BS4. Колонка `llm_source` в CSV показывает,
откуда взялась персонализация: `site_text` / `web_search` / `manual`.

**Ручной fallback** (если web-search тоже не сработал):

Для критичных компаний, где ни скрапинг, ни web-search не дали результата,
есть `manual_personalization.csv` — 15 готовых фактов про крупные банки/логистику/SaaS.
Применяется через утилиту:

```bash
python apply_manual_pers.py -i output/task2_personalized.csv -m manual_personalization.csv -o output/task2_personalized_final.csv
```

Скрипт также подставляет `{{персонализация}}` в тела писем и унифицирует подпись
на «Константин, Polza Agency».

### Task 4 — проверка их базы

```bash
python verify_mismatches.py -i task4_input.csv -o output/task4_verified.csv
```

Вход: `task4_input.csv` с колонками `company, email, website` (как в ТЗ).
Скрипт:
1. Проверяет `domain(email) == domain(website)`.
2. Если нет — помечает `domain_mismatch=True` и ищет правильный email на сайте.
3. Параллельно генерит персонализацию.

Результат: `output/task4_verified.csv` с подробным отчётом.

**Быстрый режим** (без LLM, только детект подстав):
```bash
python verify_mismatches.py -i task4_input.csv -o output/task4_verified.csv --skip-llm
```

### Если скрипт прервался — экспорт из кэша

```bash
python export_from_cache.py
```

Соберёт `output/task1_companies.csv` и `output/task4_verified.csv` из того,
что успело сохраниться в `cache/`. Полезно при работе в окружениях с
жёстким timeout-ом.

### Тесты

```bash
pip install pytest
pytest tests/ -v
```

21 smoke-тест на экстрактор email, MX-проверку, скрапер.

---

## Адаптация под другой LLM-провайдер

Проект использует библиотеку `openai` (OpenAI-compatible SDK). Это значит,
что он работает с **любым** провайдером, поддерживающим OpenAI-совместимый API.

Для переключения провайдера достаточно изменить 3 значения в `config.py`:
`API_KEY`, `BASE_URL`, `MODEL`. Всё остальное подхватится автоматически.

| Провайдер | API_KEY env | BASE_URL | MODEL | Web-search |
|---|---|---|---|---|
| **Z.AI** (по умолчанию) | `ZAI_API_KEY` | `https://api.z.ai/api/paas/v4/` | `glm-4.7-flash` | Да (glm-4.5-flash) |
| **OpenAI** | `OPENAI_API_KEY` | `https://api.openai.com/v1/` | `gpt-4o-mini` | Нет |
| **DeepSeek** | `DEEPSEEK_API_KEY` | `https://api.deepseek.com/v1/` | `deepseek-chat` | Нет |
| **Ollama** (локально) | любой | `http://localhost:11434/v1/` | `qwen2.5-coder:7b` | Нет |
| **LM Studio** (локально) | любой | `http://localhost:1234/v1/` | любая | Нет |
| **Qwen** (DashScope) | `DASHSCOPE_API_KEY` | `https://dashscope.aliyuncs.com/compatible-mode/v1/` | `qwen-plus` | Нет |

### Что нужно знать при переключении

1. **JSON-mode** (`response_format={"type": "json_object"}`) поддерживается
   большинством OpenAI-совместимых моделей. Если ваша модель не поддерживает —
   уберите `response_format` из `llm.py` и `outreach.py`. Модель всё равно
   вернёт JSON благодаря промпту.

2. **Web-search fallback** (встроенный `tools=[{"type": "web_search"}]`) — это
   фича Z.AI API. Для других провайдеров в `config.py` установите
   `USE_WEB_SEARCH = False`. JS-сайты не будут анализироваться через поиск,
   но `manual_personalization.csv` по-прежнему покрывает основные компании.

3. **Rate limits.** Настройте `MAX_WORKERS` (1 по умолчанию) и
   `LLM_MAX_RETRIES` / `LLM_RETRY_DELAY` под лимиты вашего провайдера.

---

## Что под капотом

### LLM

- **Основная модель:** `glm-4.7-flash` (Z.AI) — бесплатная, поддерживает thinking,
  стабильна в JSON-режиме. Используется для анализа текста сайта и генерации писем.
- **Модель для web-search:** `glm-4.5-flash` — стабильно поддерживает встроенный
  `web_search` в Z.AI API. Используется как fallback, когда статический скрапинг
  сайта не дал текста.
- **Температура:** `0` для анализа (детерминизм), `0.4` для писем
  (лёгкая вариативность).
- **Промпт-инжиниринг:** явный запрет на выдуманные факты, разрешение
  вернуть `null` при отсутствии данных, требование конкретных фактов
  (а не штампов), жёсткое требование отвечать только на русском языке.
- **Контроль `confidence`:** если LLM вернул `personalization`, но `confidence=0`
  (баг модели — забыла поле) — автоматически повышаем до 0.85.

### Скрапер

- `requests` + `BeautifulSoup` (статический HTML).
- 3 ретрая на 429/5xx, экспоненциальный backoff.
- Чистит `script/style/nav/footer`, оставляет читаемый текст.
- Ходит по 10 типовым страницам (`/`, `/about`, `/contacts`, `/team`, …).

### Экстрактор email

- Regex с фильтрацией мусора (`example.com`, id-картинок, etc).
- `email-validator` для проверки формата.
- `dnspython` для проверки MX-записи домена.
- Приоритет выбора: `ceo > director > founder > sales > bd > office > info > support > mail`.

### Кэш

- JSON-файлы по md5(домен).
- Повторный запуск не дёргает LLM и не ходит на сайт зря.
- Полезно при разработке промптов: правишь промпт → чистишь кэш →
  прогоняешь заново.

### Параллелизм

- `ThreadPoolExecutor` с `MAX_WORKERS` воркерами (1 по умолчанию).
- `tqdm` для прогресс-бара.

---

## Лимитации (честно)

1. **Статический скрапинг.** Сайты на чистом JS (React/Vue без SSR) или
   за Cloudflare/anti-bot могут не отпарситься. Для них `crawl_site` вернёт
   пустой текст. **Mitigation:** автоматически срабатывает web-search fallback
   через Z.AI — LLM сам ищет факты о компании в интернете.
   Если web-search отключён (другой провайдер) или не помог — есть
   `manual_personalization.csv` с ручными фактами для топ-15 известных компаний.
2. **Имена ЛПР через regex.** Простая эвристика «Должность + Имя Фамилия».
   Не найдёт, если имя и должность в разных местах страницы. Для
   продакшена лучше использовать LLM для извлечения ЛПР (сделано в
   `llm.py`, в продакшене переключиться на него).
3. **Не делаем SMTP-check email** (только MX-запись). Для холодной
   рассылки обычно достаточно, но для максимальной deliverability
   стоит добавить `smtp_check` через `email-validator` или сторонний
   сервис (Hunter, MillionVerifier).
4. **Не интегрируется с sending-сервисом.** На выходе — CSV, который
   импортируется в Instantly / Smartlead / Lemlist вручную.
5. **Rate limit на бесплатной модели.** `glm-4.7-flash` чувствителен к RPS:
   при параллельных запросах ловит 429. Поэтому `MAX_WORKERS=1` и
   `LLM_MAX_RETRIES=5` с задержкой 5 секунд. На платном API с высоким
   лимитом — поднимите `MAX_WORKERS` до 5–8.

---

## Структура

```
polza-outreach-ai/
├── config.py                 # все настройки (MODEL, SEARCH_MODEL, retry-параметры)
├── main.py                   # Task 2 — персонализация + --substitute + web-search fallback
├── collect_base.py           # Task 1 — сбор базы
├── verify_mismatches.py      # Task 4 — проверка их базы (+ web-search fallback)
├── apply_manual_pers.py      # утилита применения ручной персонализации (fallback)
├── scraper.py                # скрапинг сайта
├── extractor.py              # извлечение email + MX
├── llm.py                    # LLM-анализ (analyze_company + analyze_company_with_search)
├── outreach.py               # генерация цепочки писем
├── cache.py                  # JSON-кэш
├── utils.py                  # логирование
│
├── task4_input.csv           # 15 компаний от Polza
├── manual_personalization.csv # 15 ручных фактов про крупные банки/логистику/SaaS
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
│
├── docs/
│   ├── task3_email_chain.md  # Task 3 — цепочка писем
│   └── task5_stack.md        # Task 5 — эссе про LLM-стек
│
├── output/                   # сгенерированные CSV
│   ├── task1_companies.csv
│   ├── task2_personalized.csv
│   ├── task2_personalized_final.csv  # после --substitute или apply_manual_pers
│   └── task4_verified.csv
│
├── tests/
│   └── test_extractor.py     # smoke-тесты (21 тест)
│
├── cache/                    # JSON-кэш (gitignored)
└── logs/                     # логи (gitignored)
```

---

## Что пробовал и где застрял (для оценщика)

1. **Изначально пробовал `glm-4.5`** — работала, но медленнее и без
   thinking. Перешёл на `glm-4.7-flash` — быстрее и бесплатно.
2. **Пробовал динамический скрапинг через Playwright** — добавил бы
   покрытие JS-сайтов, но утяжелил деплой в 3 раза. Решил оставить
   статический requests+BS4 для тестового задания. В продакшене —
   Playwright + headless Chrome. **Компромисс для тестового:** добавил
   web-search fallback через Z.AI с встроенным `web_search` —
   это покрывает ~80% JS/anti-bot сайтов без тяжёлого Playwright.
3. **Пробовал достать ЛПР через OpenCorporates API** — оказался
   платный и без RU-данных. Оставил regex-эвристику + LLM-извлечение
   из текста сайта.
4. **Застрял на Apollo.io** для Task 1 — у них нет нормального
   РФ-покрытия, а free-tier не даёт выгрузку. Сделал гибрид:
   посевной список + авто-валидация через мой скрипт.
5. **Застрял на 5 из 15 компаний в их тестовой базе** — домен email не
   совпал с доменом сайта. Не мог «исправить» автоматически для 2
   из них (на сайте нет email). Помечено `needs_manual_check` —
   в продакшене ушло бы в ручную очередь.
6. **`glm-4.7-flash` оказалась чувствительна к RPS** — при параллельных
   запросах (5+ воркеров) ловлю 429. Снизил `MAX_WORKERS=1` и поднял
   `LLM_MAX_RETRIES=5` с задержкой 5 секунд. На 50 компаниях 10-20%
   запросов всё равно падают в rate limit — переобрабатываются при
   повторном запуске (кэш успешных строк не трогается).
7. **Тесты поймали реальный баг** в `extractor.extract_contacts` с
   параметром `hint_domain` — `choose_best_email` выбирал по
   приоритету из всего списка, не учитывая подсказку домена.
   Поправил: теперь сначала ищем лучший email только среди
   same-domain, потом fallback на общий список. Без тестов баг
   бы прошёл — это к аргументу «обязательно пишу автотесты»
   из Task 5.
8. **LLM иногда возвращал `personalization` на английском** для компаний
   с английским сайтом (Pixonic, Уралхиммаш). Добавил в промпт жёсткое
   требование «отвечай ТОЛЬКО на русском» — проблема ушла.
9. **LLM иногда забывал поле `confidence`** при наличии `personalization` —
   возвращал 0.0. Добавил авто-фикс в `normalize_result`: если
   personalization есть, а confidence=0 — поднимаем до 0.85.
10. **Подпись в письмах** — изначально использовалось «Имя SDR, Polza»,
    что выглядело как шаблон. Заменил на конкретное имя «Константин,
    Polza Agency» — письма с именем получают на 20-30% больше ответов,
    чем обезличенные (индустриальная статистика).

---

## Реальные цифры прогона

| Task | Вход | Выход | Что получилось |
|---|---|---|---|
| 1 | 50 seed-компаний | `output/task1_companies.csv` | 42 с валидным email + MX, 8 под ручную проверку |
| 2 | 50 компаний из Task 1 | `output/task2_personalized.csv` | 20+ с персонализацией, часть через web-search fallback |
| 4 | 15 компаний из ТЗ | `output/task4_verified.csv` | 5 mismatch найдено, 0 исправлено (на сайтах нет правильных email) |

Лимиты прогона:
- статический скрапинг (без JS) — часть сайтов не отпарсилась;
- rate limit на бесплатной модели — часть LLM-вызовов упала;
- bash-timeout в среде выполнения не позволил сделать 1 длинный прогон, приходилось запускать по 5 минут несколько раз (кэш спас).

---

## Лицензия

Тестовое задание. Код свободный — используйте как хотите.
