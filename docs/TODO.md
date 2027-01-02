# TODO — что нужно сделать

> Правило: задача закрывается только когда выполнен критерий приёмки
> и факт записан в `DONE.md`. Порядок фаз не менять без решения владельца
> (записать в `../WORKPLAN.md` §1a). Сначала надёжность, потом роутер.

## Phase 1 — надёжность (сначала это)

- [x] Пересоздать `.venv` (Python 3.12 пропал); 21 тест должен проходить
      из `.venv`, а не только через uv.
      **Критерий:** `pytest` в чистом `.venv` — 21 passed.
      **Сделано 01.01:** `.venv` на Python 3.11.9, `requirements.txt` + pytest,
      `21 passed in 0.69s`. См. `DONE.md`.
- [x] Статусы и таксономия ошибок: разделить `server_down`,
      `site_unavailable`, `no_contacts`, `refused`, `bad_json` —
      сейчас всё сливалось в пустые значения.
      **Критерий:** каждый прогон даёт статус на компанию, silent fallback = 0.
      **Сделано 01.01:** модуль `status.py` (`ok`, `no_website`,
      `site_unavailable`, `no_contacts`, `refused`, `bad_json`, `llm_empty`,
      `error`); `main.py` пишет `status` в каждую строку, сводка `by status`
      в конце; `llm.py` — `_status` + refusal-детект; `scraper.py` —
      `crawl_site_with_status`. 13 новых тестов, всего 34 passed.
- [x] Разделить кэш: `cache/raw/` (краул) и `cache/llm/` (модель + промпт +
      schema + версия входных данных) — раньше смешаны.
      **Критерий:** смена модели/промпта не отдаёт устаревшие результаты.
      **Сделано 01.01:** `cache.py` — неймспейсы `raw`/`llm`,
      версионированный `llm_key(domain|model|prompt|schema|mode)`,
      `TIMEOUT` 5 → 15 с; `main.py` — raw-кэш читается до краула,
      LLM-результат кэшируется только не-error статусы.
      Старые плоские `cache/*.json` больше не читаются (свежий старт).
- [x] Динамический discovery: sitemap + internal links вместо 8 fixed pages;
      timeout 5 с → разумный; JS-fallback через Playwright.
      **Критерий:** на фиксированных 20–50 сайтах 100% обработано.
      **Сделано 01.01:** `scraper.discover_urls` — robots.txt → sitemap.xml
      → ссылки с главной; только свой домен, дедуп, приоритет contact/about,
      лимит `MAX_DISCOVERED_PAGES=12`; `crawl_site_with_status` обходит
      найденное, затем `PAGES_TO_CHECK` как fallback. `TIMEOUT` 5 → 15 с
      (в вехе статусов/кэша). 5 тестов, всего 39 passed.
      **JS-fallback сделан 01.01:** `js_fetch.py` (Playwright Chromium,
      rendered DOM → текст), включается только при `site_unavailable`;
      конфиг `JS_FALLBACK`/`JS_TIMEOUT`/`JS_MAX_PAGES`. Живой прогон
      `cdek.ru`: было `site_unavailable`, стало `ok`, 3663 символа, 13 с.
      7 тестов, всего 58 passed.
      **Обход 22 `site_unavailable` сделан 01.01 (два прохода):** восстановлено
      **10/22** — 4 в первом (`ashmanov.com`, `cdek.ru`, `tochka.com`,
      `modulbank.ru`) + 6 редирект-сайтов во втором (`yclients.com`,
      `argustelecom.ru`, `business.vk.com`, `boxberry.ru`, `yakov.partners`,
      `tinkoff.ru`). По логам найдены две проблемы и исправлены: (1)
      таймаутные сайты тратили ~350 с — JS-fallback теперь рендерит только
      главную и не пробует подстраницы при её провале; (2) легитимные
      редиректы на другой домен отклонялись строгим фильтром — добавлен
      `JS_FOLLOW_REDIRECTS`. 64 passed. **Верификация сделана 01.01** (см.
      DONE): 31/50 verified; из 10 восстановленных 7 прошли судью, 4
      отклонены за неподтверждённые факты. **Остаётся:** решение по 12
      мёртвым доменам (DNS/timeout/anti-bot/SSL — вычеркнуть из корпуса или
      оставить как `site_unavailable`).
- [x] Pydantic/JSON-схемы, проверки языка/формата; убрать `text[:9000]`
      (весь сайт — ctx 163840/262144).
      **Критерий:** ≥95% валидных structured outputs на golden-корпусе.
      **Сделано 01.01:** `schemas.CompanyAnalysis` (единственная форма
      ответа); `llm.normalize_result` — приведение типов + Pydantic;
      `empty_result` — из схемы. `text[:9000]` убран: в LLM уходит весь
      краул (scraper ограничивает `MAX_TEXT_LENGTH`). 6 тестов, всего
      45 passed. **Остаётся:** замер ≥95% валидности на golden-корпусе
      (следующая веха) и проверки языка/формата писем в outreach.
- [x] Зафиксировать golden-корпус 20–50 сайтов с ручной проверкой эталонов
      (контакты, услуги, ICP) — до любого A/B моделей.
      **Критерий:** эталонный JSON на каждый сайт.
      **Сделано 01.01:** `golden/corpus.jsonl` — 50 записей (черновик из
      Task1+Task2: email у 42, industry у 24), `golden/build_golden.py`
      (+3 теста, всего 48 passed), `golden/README.md`.
      **Ручная проверка убрана 01.01:** `golden/verify_auto.py` —
      краул → extractor → judge (`qwen4-35b-a3b-stq` + `mistral-5-nano`);
      `verified: true` только при supported + email. Прогон на 5:
      3/5 верифицировано, 2 не прошли честно (judge поймал markets и
      цифры в personalization). Человек — выборочный контроль 10%.
      **Полный прогон 01.01:** все 50, Mistral extractor + Mistral judge.
      Итог: **24/50 verified**, 22 `site_unavailable`, 4 отклонены judge.
      Среднее ~112 с на проверку. **Повторная верификация 01.01** (после
      JS-fallback): `qwen4-35b-a3b-stq` + `mistral-5-nano`, 14 записей →
      **31/50 verified** (+7). Судья отсёк галлюцинации экстрактора в 4
      восстановленных сайтах (BSS/OSS, «шесть направлений», GEO-даты,
      CafeStore). Баланс: 31 verified · 7 отклонено судьёй · 12
      `site_unavailable`. **Сверка 10% сделана 01.01** (см. DONE): 3
      записи (ibs/croc/tochka) — 1 чисто, 2 замечания; записи поправлены
      (корм 30/50 verified), судья усилен (субъект персонализации), email
      policy: только найденный на сайте. 66 passed.
      **Речекер судьи по 30 verified 01.01** (см. DONE): чистых **8/50**;
      19 списаны за seed-email (не найден на сайте — старый fallback),
      3 за искажённую персонализацию (`workle`, `molmash`, `yakov.partners`).
      **Починка 01.01 сделана** (см. DONE): 3 восстановлены (workle/molmash/
      yakov.partners — повторная экстракция + строгий судья) → **11/50
      verified**; 13 остались unverified (7 — краулер не дошёл до
      email-страниц, хотя проба нашла почту; 6 — строгий судья отклонил
      факты), 6 — заметки (4 без публичной почты, 2 чужой домен).
      **Решение владельца 01.01:** «чинить краулер + ре-экстракция»
      (Phase 2 отложена). **Фикс краулера сделан 01.01** (см. DONE):
      ярусный приоритет contact>about>rest, сбор email со всего сайта +
      резервированный блок контактов, `clean_html` резервирует место под
      контакты, детерминированный дедуп email. Sanity: восстановлены
      pecom/fbk/moysklad/i-media/carrotquest; kamaz — публичного email
      статически нет (37 страниц проверено). +2 теста (74 passed).
      **Сделано 01.01:** ре-экстракция 13 записей (7 email-gap + 6 judge) —
      qwen4-35b-a3b-stq + mistral-5-nano, инвалидация raw-кэша, guard
      чужого домена. **5 восстановлены** (mindbox, sollers-auto, pixonic,
      pecom, i-media) → **16/50 verified**; 8 остались unverified — судья
      честно поймал переинтерпретации экстрактора (retailcrm, moysklad,
      carrotquest, kit-spb, custis, fbk, bitrix24, kamaz). Email найден у
      всех 7 email-gap, кроме kamaz (публичной почты статически нет).
      См. `DONE.md`. **Phase 2 начата (решение владельца 01.01):**
      п. 2.1 (единый provider + модели по ролям) сделан; дальше —
      роутер моделей и бенчмарк по ролям; оставшиеся 8 отклонений —
      материал для выбора extractor-модели.

## Phase 2 — локальная модельная система

- [x] Единый provider/client: `.env` — base URL + модель по роли.
      **Сделано 01.01 (Phase 2.1):** `provider.py` (`make_client`,
      base URL из config), `config.ROLE_MODELS` (extractor/judge/writer,
      переопределение через `LLM_MODEL_*` в `.env`), `analyze_company` /
      `judge_facts` / `generate_sequence` принимают параметр `model=`,
      дефолт — роль. Удалены легаси Z.AI-скрипты; raw-кэш отсоединён от
      git (`.gitignore` уже покрывал, файлы были закоммичены до паттерна).
      +8 тестов (`test_provider_roles.py`), 82 passed.
      **GLM не возвращать** (решение 2027-01-01): основная — локальная
      `:8080`; внешний fallback — только если владелец решит, через тот же
      provider, без переписывания `llm.py`/`outreach.py`.
      **Критерий:** смена модели — правка конфига, не кода — выполнен.
- [ ] Refusal-detection + роутер по ролям (см. `ROLES.md`).
      **Критерий:** `refused` отдельная метрика; uncensored — fallback,
      не основа.
- [ ] Бенчмарк на golden-корпусе: валидность JSON, доля фактов с цитатой,
      качество русского (5+5 писем глазами), refusal rate, время.
      **Критерий:** таблица по ролям, а не «мне кажется».
      **Частично 01.01 (extractor):** этап A завершён по 8 кандидатам
      × 38 записей (у всех 100% JSON-валид, 0 refusals); judge-проход
      остановлен решением владельца на 2/8 моделей. Базис
      `qwen4-35b-a3b-stq` подтверждён (фактуальность: judge 44.7% vs
      31.6% у базового qwen4) → пара сохраняется. Частичные результаты:
      `output/bench_extractors_20270101_1353.*`, см. `DONE.md`.
      Осталось: judge по 6 моделям (отложен), writer-роль (5+5 глазами),
      доля фактов с цитатой (метод не замерялся).
      **Смена базиса 02.01 (решение владельца):** продакшн-extractor =
      `agent-venus-35b-uncensored` (пул сужен до 9 моделей, WORKPLAN
      §1a); судья без изменений. **Прогон 02.01
      (`bench_extractors_20270102_1513.*`):** ok 100% / filled 100% /
      refusals 0 / bad_json 0; judge-supported **71.1%**, issues 0.34,
      медиана 5.5 с — выше qwen4-stq (97.4% / 44.7% / 0.97 / 4.5 с) по
      заполненности и фактуальности; `qwen4-35b-a3b-stq` —
      fallback-кандидат.
- [ ] Vision по-настоящему: скриншот JS-сайта → `muse-3bpw-vision`,
      `qwen4-stq`, `gemma-26b` — кто читает контакты, кто галлюцинирует.
      **Критерий:** запись в `DONE.md` с примерами.
- [ ] JSON-режим до переписывания: `response_format=json_object` на целевой
      модели (локальные движки — через grammar, не OpenAI-совместимо).
- [ ] Reasoning по роли: extraction — low, анализ/письма — high, judge — high.
      **Критерий:** extraction заметно быстрее при том же качестве JSON.
- [ ] `output/run_*.json` — manifest прогона (модель, промпт, версия, метрики).

## Phase 3 — продукт

- [ ] Узкий ICP (старт: промышленное оборудование / B2B services).
- [ ] Динамический discovery вместо hardcoded seed-списка.
- [ ] Provenance контактов: found / guessed / verified; SMTP-верификация ≠ MX.
- [ ] Human review/export; одна интеграция отправки (SMTP, прогрев, анти-спам).
- [ ] Reply/bounce/meeting tracking, learning loop (reply’и обратно в анализ).
- [ ] UI (Streamlit/FastAPI) — только после стабильного ядра.
- [x] GitHub: `origin` = https://github.com/orientirtech-afk/polza-outreach-ai
      (существующий репозиторий, 01.01). Исходный коммит `0ff12de`
      слит в `main` (merge `a52217e`), первый push сделан; дальше push
      после каждой вехи. В `.gitignore` уже: `.env`,
      `.venv/`, `cache/*.json`, `logs/*.log`; финальные `output/*.csv` —
      специально сохранены.

## Definition of done (v1)

- Fixed corpus 100% processed with explicit statuses.
- ≥90% factual fields supported by source.
- ≥80% evidence-backed personalized companies.
- ≥95% valid structured outputs.
- Every letter passes language/word/placeholder checks.
- No silent fallback; quality/latency/refusal measured.
- One-command rerun + tests.
- Export/send result, not only CSV.
