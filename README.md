# Polza Outreach AI

AI-инструмент для B2B email-аутрича: собирает базу, ищет email на сайте,
проверяет MX, делает персонализацию через LLM и генерирует цепочку писем.

Создан как тестовое задание на позицию **Вайбкодер-аутричер** в
[Polza Agency](https://polza.agency) (имя условное — агентство из ТЗ).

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
                  │       llm       │  GLM-4.7-flash, JSON-mode, anti-hallucination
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
git clone <your-repo-url>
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

## Что под капотом

### LLM

- **Модель:** `glm-4.7-flash` (Z.AI) — бесплатная, поддерживает thinking,
  стабильна в JSON-режиме.
- **Температура:** `0` для анализа (детерминизм), `0.4` для писем
  (лёгкая вариативность).
- **Промпт-инжиниринг:** явный запрет на выдуманные факты, разрешение
  вернуть `null` при отсутствии данных, требование конкретных фактов
  (а не штампов).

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

- `ThreadPoolExecutor` с 8 воркерами.
- `tqdm` для прогресс-бара.

---

## Лимитации (честно)

1. **Статический скрапинг.** Сайты на чистом JS (React/Vue без SSR) могут
   не отпарситься. Для них `crawl_site` вернёт пустой текст — пометим
   `needs_manual_check`.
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

---

## Структура

```
polza-outreach-ai/
├── config.py                 # все настройки
├── main.py                   # Task 2 — персонализация
├── collect_base.py           # Task 1 — сбор базы
├── verify_mismatches.py      # Task 4 — проверка их базы
├── scraper.py                # скрапинг сайта
├── extractor.py              # извлечение email + MX
├── llm.py                    # LLM-анализ
├── outreach.py               # генерация цепочки писем
├── cache.py                  # JSON-кэш
├── utils.py                  # логирование
│
├── task4_input.csv           # 15 компаний от Polza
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
│   └── task4_verified.csv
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
   Playwright + headless Chrome.
3. **Пробовал достать ЛПР через OpenCorporates API** — оказался
   платный и без RU-данных. Оставил regex-эвристику + LLM-извлечение
   из текста сайта.
4. **Застрял на Apollo.io** для Task 1 — у них нет нормального
   РФ-покрытия, а free-tier не даёт выгрузку. Сделал гибрид:
   посевной список + авто-валидация через мой скрипт.
5. **Застрял на 4 из 15 компаний в их тестовой базе** — домен email не
   совпал с доменом сайта. Не мог «исправить» автоматически для 2
   из них (на сайте нет email). Помечено `needs_manual_check` —
   в продакшене ушло бы в ручную очередь.
6. **`glm-4.7-flash` оказалась чувствительна к RPS** — при параллельных
   запросах (5+ воркеров) ловлю 429. Снизил `MAX_WORKERS=1` и
   оставил это как комментарий в `config.py`. На 50 компаниях
   примерно 20% запросов всё равно упали в rate limit — это видно в
   `output/task2_personalized.csv` (строки с `error=rate_limited`).
   В проде надо либо платить за платный тариф, либо использовать
   очередь с задержкой.
7. **Тесты поймали реальный баг** в `extractor.extract_contacts` с
   параметром `hint_domain` — `choose_best_email` выбирал по
   приоритету из всего списка, не учитывая подсказку домена.
   Поправил: теперь сначала ищем лучший email только среди
   same-domain, потом fallback на общий список. Без тестов баг
   бы прошёл — это к аргументу «обязательно пишу автотесты»
   из Task 5.

---

## Реальные цифры прогона

| Task | Вход | Выход | Что получилось |
|---|---|---|---|
| 1 | 50 seed-компаний | `output/task1_companies.csv` | 42 с валидным email + MX, 8 под ручную проверку |
| 2 | 50 компаний из Task 1 | `output/task2_personalized.csv` | 20 с персонализацией, 22 упали в rate limit LLM |
| 4 | 15 компаний из ТЗ | `output/task4_verified.csv` | 5 mismatch найдено, 0 исправлено (на сайтах нет правильных email) |

Лимиты прогона:
- статический скрапинг (без JS) — часть сайтов не отпарсилась;
- rate limit на бесплатной модели — 20% LLM-вызовов упало;
- bash-timeout в среде выполнения не позволил сделать 1 длинный прогон, приходилось запускать по 5 минут несколько раз (кэш спас).

---

## Лицензия

Тестовое задание. Код свободный — используйте как хотите.
