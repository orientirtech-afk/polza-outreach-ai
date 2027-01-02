# DONE — что уже сделано (только факты)

> Правило: сюда попадает только проверенное — с датой, источником и
> (если применимо) измерением. Гипотезы и решения — в `../WORKPLAN.md`
> (§1a) и `TODO.md`. Новое — сверху, датой. Не удалять, только дополнять.

## 2027-01-02 — Бенчмарк продакшн-модели: agent-venus-35b-uncensored подтверждена

- Прогон `golden/bench_models.py --models agent-venus-35b-uncensored`
  (judge mistral-5-nano, 38 записей с raw-кэшем): результаты —
  `output/bench_extractors_20270102_1513.{json,md}`.
- **ok 100% / filled 100% / refusals 0 / bad_json 0** — 38/38 валидный
  JSON и заполненность; медиана **5.5 с**, mean 5.9 с, max 13 с.
- **judge-supported 71.1%**, issues mean **0.34** — на том же корпусе и
  том же судье, что и 01.01.
- Сравнение с qwen4-stq (01.01, `bench_extractors_20270101_1353.*`):
  filled 97.4% → 100% (+2.6 п.п.), judge 44.7% → 71.1% (+26.4 п.п.),
  issues 0.97 → 0.34; цена — медиана 4.5 → 5.5 с (+1 с). qwen4-stq
  остаётся fallback-кандидатом в пуле (решение 02.01).
- Гипотеза ROLES.md «uncensored снижает refusals» не подтвердилась
  (0 refusals и у qwen4-stq, и у uncensored) — выигрыш даёт
  фактуальность, а не устойчивость к пробам.
- Вчерашний пробел закрыт: judge по agent-venus-35b (не-uncensored)
  так и не замерен (прогон 01.01 остановлен на 3/8) — в пуле он
  заменён uncensored-вариантом, отдельного прогона не требуется.

## 2027-01-02 — Решение владельца: основная модель agent-venus-35b-uncensored

- Владелец сузил пул кандидатов на `:8080` (17 → **9 моделей**) и
  решил: основная рабочая модель (extractor/writer) =
  `agent-venus-35b-uncensored`, судья = `mistral-5-nano` (без изменений).
- Итоговый пул (9): `qwen4-35b-a3b-stq`, `qwen4-35b-a3b-uncensored-vision`,
  `agent-venus-35b-uncensored`, `muse-glimmer-1.5-unbound-3bpw-vision`,
  `muse-glimmer-1.5-coder393-efficientthink`, `inkling-2-mini`,
  `gemma-4-26b-a4b-it`, `mistral-5-nano`, `qwen3.8-flash-next`.
- Конфиг: `config.MODEL` default + `.env` `LLM_MODEL` =
  `agent-venus-35b-uncensored` (ROLE_MODELS extractor/writer
  наследуют); judge — `mistral-5-nano`. `.env.example` приведён в вид.
  Обе модели подтверждены в `/v1/models`; владелец переключил модель
  на сервере.
- **Заметки измерения (честно):**
  - в бенчмарке 01.01 `agent-venus-35b` (не uncensored) дала **лучшую
    заполненность 100%** (единственная из 8, 38/38), медiana 6.9 с;
    judge-support по ней **не замерен** (прогон остановлен на 3/8);
  - uncensored-вариант не замерен вовсе; по `ROLES.md` uncensored —
    гипотеза (снижение refusals), не замена quality-контролю;
  - `qwen4-35b-a3b-stq` (лидер фактуальности 44.7%) — fallback-кандидат
    в пуле, не удалён.
- Follow-up: бенчмарк новой пары на корпусе (judge-проход по экстракции
  `agent-venus-35b-uncensored`) — на следующем прогоне.

## 2027-01-01 — Бенчмарк экстракторов: базис подтверждён (частичный прогон)

- Харнесс `golden/bench_models.py` (`13029e6`): 8 кандидатов × 38 записей
  (все с raw-кэшем), внешний цикл — модель, внутренний — запись (один
  swap на этап), judge фиксирован (`mistral-5-nano`).
- **Этап A (экстракция) завершён по всем 8 моделям; этап B (judge)
  остановлен решением владельца на 2/8 моделей** (~35% judge-прохода).
  Частичные результаты: `output/bench_extractors_20270101_1353.{json,md}`.
- Измеренное (38 записей, median time / judge-support):
  - `qwen4-35b-a3b-stq` (базис): 4.5 с, judge **44.7%** (17/38),
    issues в среднем 0.97;
  - `qwen4-35b-a3b` (база): 3.9 с, judge **31.6%** (12/38), issues 1.39;
  - `agent-venus-35b`: 6.9 с, filled 100% (единственная модель,
    заполнившая все поля на всех записях), judge не замерен;
  - `inkling-2-mini` 8.4 с, `muse-glimmer-1.5-unbound` 9.4 с,
    `gemma-4-26b-a4b-it` 12.4 с, `qwen3.8-flash-next` 26.2 с — judge
    не замерен;
  - `mistral-5-nano`: 64.4 с — в ~14 раз базиса, для extractor не годится
    (её место — judge).
- Форматный критерий не дискриминирует: у всех 8 моделей **100% валидный
  JSON** (json-режим :8080 работает на всех), 0 refusals, 0 bad_json.
- Вывод: базис `qwen4-35b-a3b-stq` лидирует по единственной измеренной
  оси качества (фактуальность: +13 п.п. над базовым qwen4) при
  скорости близкой к лучшей → **пара сохраняется** (extractor
  `qwen4-35b-a3b-stq` + judge `mistral-5-nano`); роутеру на текущих
  данных причин менять extractor нет. Judge-проход по остальным 6 —
  отложен (по решению владельца).
- Оговорка: judge-support% — относительная метрика (судья сам может
  ошибаться; абсолютная истина — человеческая сверка), таблица даёт
  ранжирование, не истину в последней инстанции.

## 2027-01-01 — Phase 2.1: единый provider + модели по ролям

- Решение владельца: Phase 2 начата (после закрытия краулер-фикса и
  ре-экстракции, 16/50 verified).
- `provider.py` — единая точка создания OpenAI-клиента (`make_client`,
  base URL/ключ из config/.env). `llm.py` и `outreach.py` больше не
  создают клиентов сами и не читают глобальный `MODEL`.
- `config.ROLE_MODELS` — модели по ролям: extractor/writer = `MODEL`
  (дефолт `qwen4-35b-a3b-stq`), judge = `mistral-5-nano`. Переопределение
  через `.env`: `LLM_MODEL_EXTRACTOR` / `LLM_MODEL_JUDGE` /
  `LLM_MODEL_WRITER`. Смена модели — правка конфига, не кода (критерий
  пункта выполнен).
- `analyze_company(text, model=None)`, `judge_facts(text, analysis,
  model=None)`, `generate_sequence(company, model=None)` — параметр
  `model`; дефолт — роль. `verify_auto.verify_record` передаёт модели
  параметрами (ребайнд `llm.MODEL` убран).
- Удалены легаси Z.AI-скрипты (`test_key_direct.py`, `test_env_debug.py`;
  история — в git). Raw-кэш отсоединён от индекса git
  (`git rm --cached cache/raw`, файлы на диске сохранены): `.gitignore`
  покрывал `cache/**/*.json`, но 5 файлов были закоммичены до паттерна.
- Тесты: `tests/test_provider_roles.py` (+8: дефолты ролей, модель по
  роли, параметр `model=`, base_url из config); обновлён
  `test_golden.py` (лямбды под новый сигнатурный вызов). **82 passed.**
- Модели на `:8080` (17 шт., снимок 01.01): agent-venus-35b
  (+nvfp4/uncensored), gemma-4-12b-it, gemma-4-26b-a4b-it,
  inkling-2-mini, mistral-5-nano, muse-glimmer-1.5 (unbound
  +3bpw+vision, coder393-efficientthink), qwen3.8-flash-next,
  qwen4-35b-a3b (+stq/uncensored/uncensored-vision). Кандидаты
  бенчмарка по ролям — см. TODO (Phase 2).

## 2027-01-01 — Ре-экстракция 13 записей: 5 восстановлены, честно 16/50

- Ре-экстракция 13 записей (7 email-gap + 6 judge-rejected) после фикса
  краулера: `qwen4-35b-a3b-stq` + строгий судья `mistral-5-nano`,
  инвалидация устаревшего raw-кэша, guard чужого домена. Проводник ~50 мин.
- **Восстановлены 5/13** (`verified: true`):
  - email-gap 4/7: `mindbox` (info@mindbox.ru), `sollers-auto`
    (pr@sollers-auto.com), `pixonic` (inbox@pixonic.com), `pecom`
    (pecom@pecom.ru);
  - judge-rejected 1/6: `i-media` (info@i-media.ru) — новый текст покрыл
    markets-утверждения, судья пропустил.
- **8/13 остались unverified** — судья честно поймал переинтерпретации
  экстрактора (уже не проблема краулера):
  - `bitrix24` — рынок «Россия» не в тексте; email на чужом домене
    (pr@1c-bitrix.ru) — явная заметка;
  - `kamaz` — субъект персонализации (обращение к посетителю, не ПАО
    «КАМАЗ») + публичного email нет (проверено 37 страниц);
  - `fbk` — markets (фарма/лизинг/банки/страхование только в новостях) +
    принадлежность «ФБК Право» группе не заявлена;
  - `retailcrm` — субъект персонализации: цифры кейса клиента (аптечная
    сеть), а не собственные показатели RetailCRM;
  - `moysklad` — внедрение «под ключ» прямо не заявлено в тексте;
  - `carrotquest` — судья поймал склейку двух людей (Дмитрий — сооснователь
    Carrot quest; Дима Сергеев — директор «Истоки»);
  - `kit-spb` — рынок (только Санкт-Петербург/КАД) + поставка весов и
    принтеров прямо не заявлена;
  - `custis` — принадлежность продуктов Axiom JDK Pro/Certified и Libercat
    CUSTIS не заявлена + рынок («критическая инфраструктура, ГИС и АСУ ТП» —
    только область применения Axiom JDK Certified);
- Корпус: **16 verified · 22 отклонено · 12 `site_unavailable`** (50).
  Email найден на сайте у всех 7 email-gap-сайтов, кроме kamaz (публичной
  почты статически нет). DoD «100% обработано с явными статусами» —
  выполнено.
- Вывод: дыра покрытия краулера закрыта (ярусный приоритет + блок
  контактов + резерв бюджета сработали на 5 сайтах из пробы); оставшиеся
  8 отклонений — качество экстрактора (галлюцинации/fallback-шаблоны),
  материал для Phase 2 (бенчмарк моделей по ролям + роутер).

## 2027-01-01 — Фикс краулера (раунд 2): приоритет страниц + сбор email со всего сайта

- Решение владельца 01.01: «чинить краулер + ре-экстракция» — Phase 2
  отложена до ре-экстракции 13 записей.
- Диагноз потери email (diag_missed.py / diag_missed2.py / diag_cq.py):
  - `pecom`, `i-media` — email дописывался в конец главной ПОСЛЕ бюджета
    6000 и срезался общим обрезом;
  - `fbk` — email на позиции 2328 текста /contacts при бюджете страницы 2000;
  - `moysklad` — /company/contacts/ 4–5-й в очереди; все /company/* имели
    один ранг «company», бюджет помещал лишь несколько подстраниц;
  - `carrotquest` — видимый текст 28667 символов: email глубже обрезки
    `clean_html [:12000]`, а mailto, дописанный в конец, срезался же обрезом.
- Правки (коммит `f514039`, `scraper.py` + `extractor.py`):
  - ярусный приоритет страниц discovery: contact (0) > about (1) > rest (2),
    стабильная сортировка;
  - краулер собирает email из ПОЛНОГО текста каждой страницы (до обрезки
    бюджетом) и резервирует в конце текста блок «Контакты, найденные на
    страницах сайта»;
  - `clean_html` резервирует место под все email страницы (видимый текст +
    mailto + обфусцированные) до финального обрезка `[:MAX_TEXT_LENGTH]`;
  - `extract_emails` — дедуп с сохранением порядка (ранее объединение
    множеств: порядок не детерминирован из-за рандомизации хэшей строк;
    поймано «плавающим» тестом).
- Тесты: +2 регрессии (email за бюджетом страницы доходит через блок
  контактов; /company/contacts/ раньше /company/careers/) — **74 passed**.
- Sanity нового краулера (sanity_crawl2.py): восстановлены email —
  `pecom` (pecom@pecom.ru), `fbk` (sale@fbk.ru, fbk@fbk.ru), `moysklad`
  (support@/mkt@/partners@moysklad.ru), `i-media` (info@i-media.ru),
  `carrotquest` (support@carrotquest.io). `bitrix24` — только чужой домен
  1c-bitrix.ru (как и раньше).
- `kamaz`: проверено 37 страниц (discovery + sitemap-пути + типовые путей) —
  публичного email статически нет; `export@kamaz.ru` из прежней пробы
  статически не подтверждён. Запись остаётся с явным статусом.
- Ре-экстракция 13 записей (7 email-gap + 6 judge-rejected) запущена:
  `qwen4-35b-a3b-stq` + `mistral-5-nano`, инвалидация raw-кэша, guard
  чужого домена (прецедент aitarget/boxberry). Итог — см. следующий
  запись после завершения.

## 2027-01-01 — Починка 19 списанных записей: 3 восстановлены, честно 11/50

- Решение владельца 01.01: весь план (ре-краул 13 + верификация, заметки
  4+2, повторный прогон workle/molmash/yakov.partners). Проводник 1929 с.
- **Восстановлены 3/3**: `workle.ru` (support@workle.ru), `molmash.ru`
  (sales@molmash.ru), `yakov.partners` (info@yakovpartners.ru) —
  повторная экстракция + строгий судья прошли.
- **13 ре-краулов остались unverified:**
  - **7 — экстрактор не нашёл email на сайте** (`bitrix24`, `mindbox`,
    `sollers-auto`, `kamaz`, `pixonic`, `pecom`, `fbk`). Но живая проба
    нашла почту компании на контакт-страницах (`pr@1c-bitrix.ru`,
    `info@mindbox.ru`, `info@sollers-auto.com`, `export@kamaz.ru`,
    `inbox@pixonic.com`, `pecom@pecom.ru`, `fbk@fbk.ru`) — краулер с
    discovery до них не дошёл (типовые пути /contacts, /kontakty — 404).
    Это дыра покрытия краулера, а не «почты нет».
  - **6 — строгий судья отклонил факты:** `retailcrm` (персонализация про
    клиента-аптечную сеть, а не про RetailCRM; «1 500 аптек», не «точек»),
    `moysklad` (markets «Россия» прямо не заявлен), `carrotquest`
    (industry «SaaS» не указан), `i-media` (markets частично), `kit-spb`
    (markets), `custis` (products: ПКИ «совместно с ЭТП ГПБ» vs «CUSTIS
    самостоятельно»).
- **6 заметок без LLM:** 4 — публичной почты нет, формы/чаты (`kontur`,
  `performance-lab`, `cdek`, `tinkoff`); 2 — почта не на домене компании
  (`aitarget`→support@evido.me, `boxberry`→help@dostavka.yandex.ru).
- Корпус: **11 verified · 27 отклонено · 12 `site_unavailable`**. Честное
  состояние: verified = только прошедшие строгого судью + email, найденный
  на сайте. Все 50 записей имеют явный статус — DoD «100% обработано»
  по-прежнему выполнено.
- Вывод: строгий судья работает (ловит subject-ошибки и галлюцинации
  markets/products); узкие места — выбор страниц краулером (email-страницы
  не доскрэлены) и переинтерпретация экстрактором.

## 2027-01-01 — Речекер судьи по 30 verified: 22 списаны, чистых 8

- Прогон judge-only (`mistral-5-nano`, усиленный prompt 01.01) + детерминированная
  проверка «email есть в raw-тексте сайта» по всем 30 verified (1217 с).
- **Итог: 8/50 verified.** Выжили: `yclients.com`, `sibur.ru`, `uralchem.com`,
  `sozvezdie.ru`, `energomera.ru`, `adventum.ru`, `ibs.ru`, `tochka.com`.
- **Списаны 22:**
  - **19 — seed-email не найден на сайте** (`bitrix24`, `retailcrm`,
    `moysklad`, `kontur`, `carrotquest`, `mindbox`, `sollers-auto`, `kamaz`,
    `aitarget`, `pixonic`, `i-media`, `performance-lab`, `cdek`, `boxberry`,
    `pecom`, `kit-spb`, `fbk`, `custis`, `tinkoff`). Старый `verify_auto`
    подставлял seed из Task1-черновика через fallback (`sales@домен` —
    угаданный шаблон). Ровно «silent fallback», который запрещает DoD.
  - **3 — строгий судья отклонил персонализацию:** `workle.ru` («150+
    предложений» в банках/страховании/туризме — в тексте этого сужения нет),
    `molmash.ru` («комплект» приписан не тому проекту), `yakov.partners`
    (третье направление искажено).
- **Проба живых сайтов (19 доменов):** у 13 почта компании на сайте ЕСТЬ
  (у 2 seed-почта оказалась настоящей — `moysklad`, `mindbox` — краулер
  просто не доскрэлил из-за обрезки текста на 12000); у 4 публичной почты
  нет (формы/чаты: `kontur`, `performance-lab`, `cdek`, `tinkoff`); у 2
  почта не на домене компании (`aitarget`→evido.me, `boxberry`→яндекс).
- Вывод: «verified» в полном прогоне был завышен из-за seed-fallback почты;
  речекер вернул корпус к честному состоянию. Починка 19 записей
  (ре-краул discovery + email из найденного + строгий судья) — следующая
  веха, см. `TODO.md`.

## 2027-01-01 — Сверка 10% verified: 2 замечания, которые судья пропустил

- Отбор (seed=20270101): 3 из 31 verified — `ibs.ru`, `croc.ru`,
  `tochka.com`. Полный дамп (поля эталона + исходный текст сайта):
  `output/spotcheck_10pct.md`.
- **`ibs.ru` — чисто:** email в тексте, все 5 продуктов, раздел «Отрасли»
  = markets, Григорий Кочаров — гендиректор, кейс Rubbles/METRO — в тексте.
- **`croc.ru` — email не подтверждён:** `sales@croc.ru` — seed из корпуса,
  в крауленом тексте сайта нет ни одного email, `mx_valid=False`.
  `verify_auto.py` подставлял seed через fallback. **Правка:**
  `email=null`, `verified=false` (корпус 31 → 30 verified).
- **`tochka.com` — неверный субъект персонализации:** «Вы обслуживаете
  бизнес на тарифах от 0 до 8 000 ₽» — тарифы у Точки *для клиентов*, а не
  для неё самой; судья пропустил (факты в тексте есть). **Правка:**
  «Вы предлагаете бизнес-тарифы от 0 до 8 000 ₽ в месяц и единый кабинет
  селлера для маркетплейсов.» — перепроверено усиленным судьёй
  `mistral-5-nano`: supported=true, `verified=true` (остаётся 30).
- **Исправления в коде:** (1) `verify_auto.py` — email только найденный на
  сайте, seed-fallback убран; (2) `JUDGE_SYSTEM_PROMPT` — проверка субъекта
  персонализации + цифры/имена/даты без переинтерпретации; (3) +2 теста
  (регрессии сверки), всего **66 passed**.
- Вывод: из 3 проверенных — 1 чистый. Автоматический судья не ловит
  ошибки субъекта предложения и seed-подстановки почты; выборочная
  ручная сверка нужна.
- Решение владельца 01.01: 12 мёртвых `site_unavailable` остаются в корпусе
  (WORKPLAN §1a) — DoD «100% обработано с явными статусами» выполнено.

## 2027-01-01 — Повторная верификация: 31/50 verified (qwen-экстрактор + mistral-судья)

- Прогон `verify_auto.py --skip-unavailable --model qwen4-35b-a3b-stq
  --judge mistral-5-nano` по 14 записям (10 восстановленных JS-fallback +
  4 ранее отклонённых судьёй). Мёртвые 12 пропущены (не тратим краул).
- **Итог: 31/50 verified** (было 24, **+7**).
- Заново верифицированы (7): `yclients.com`, `workle.ru`, `cdek.ru`,
  `boxberry.ru`, `yakov.partners`, `tinkoff.ru`, `tochka.com`. `workle.ru`
  прошёл в этот раз (ранее судья отклонял personalization) — новая модель
  дала поддерживаемый текст.
- **Судья поймал неподтверждённые факты в 4 восстановленных сайтах**
  (остались `verified=False`, это честные negative-примеры, не ошибки
  краула): `argustelecom.ru` (industry «BSS/OSS» отсутствует в тексте),
  `business.vk.com` (markets «IT-разработчики/HR» не названы; personalization
  «шесть направлений» противоречит восьми), `ashmanov.com` (personalization
  «GEO с 2001» — в тексте 2001 только основание агентства), `modulbank.ru`
  (personalization «Вы запустили CafeStore» не подтверждена).
- Ранее отклонённые и не прошедшие снова (3): `amocrm.ru` (markets),
  `business.skyeng.ru` (not supported; no email), `progression.ru`
  (not supported).
- **Баланс корпуса:** 31 verified · 7 отклонено судьёй (текст есть) ·
  12 `site_unavailable` (мёртвые/заблокированные). Сумма 50.
- Вывод: JS-fallback снял 10 сайтов из «мёртвых»; судья работает — отсекает
  галлюцинации экстрактора (BSS/OSS, «шесть направлений», GEO-даты).

## 2027-01-01 — Второй проход JS-fallback: +6 редирект-сайтов, итого 10/22

- После исправлений (главная первой + `JS_FOLLOW_REDIRECTS`) повторный обход
  вернул **6 сайтов**, которые в первом проходе отклонялись как «редирект на
  чужой домен»: `yclients.com` (5962 симв., 4.8 с), `argustelecom.ru`
  (6034, 3.3 с), `business.vk.com` (3468, 6.5 с), `boxberry.ru` (3631, 3.7 с),
  `yakov.partners` (5541, 5.7 с), `tinkoff.ru` (8132, 32.9 с).
- **Итого восстановлено 10 из 22** (4 в первом проходе + 6 здесь). Тексты в
  `cache/raw/`.
- Осталось **12 `site_unavailable`** по причинам: DNS не резолвится
  (`pledin.ru`, `tmhcompany.com`, `lpseverny.ru`), connection/read timeout
  (`salesap.ru`, `iskra.ru`, `b1.team` ~352 с, `ratek.su` 363 с), connection
  refused (`bdo.ru`), 401 anti-bot (`dellin.ru`), SSL hostname mismatch
  (`ladomir.ru`), SSL handshake (`delobank.ru`), рендер без текста
  (`sovcombank.ru`).
- Замечание: таймаутные сайты по-прежнему тратят ~350 с — это статический
  краулер (robots+sitemap+главная+8 fixed pages, каждая по 15 с), а не
  JS-fallback. В верификации они пропускаются `--skip-unavailable`,
  повторный обход не тратится.

## 2027-01-01 — Служебные пути привязаны к корню проекта (не к CWD)

- Найдено при диагностике кэша: `CACHE_DIR`/`OUTPUT_DIR`/`LOG_FILE` были
  относительными (`"cache"`, `"output"`, `"logs/run.log"`) и разрешались от
  текущей рабочей директории. Запуск из другой папки создавал новый пустой
  `cache/` — кэш фрагментировался, верификация повторно краулила всё.
- `config.py`: `PROJECT_ROOT = Path(__file__).parent` + `_abs_path()`;
  `CACHE_DIR`, `OUTPUT_DIR`, `LOG_FILE` теперь абсолютные от корня проекта
  (env-переопределение сохранено). Файлы никуда не переехали — проект и так
  запускается из корня; изменена только устойчивость к CWD.
- Проверка: запуск диагностического скрипта из `C:\Basalt` теперь находит
  тот же `cache/raw` проекта (раньше — пустой). `+2 теста, 64 passed`.

## 2027-01-01 — Обход 22 `site_unavailable`: 4 восстановлены + исправления JS-fallback

- Обход всех 22 записей с `site_unavailable` (скрипт
  `recrawl_unavailable.py`, JS-fallback): **4/22 восстановлены**:
  `ashmanov.com` (12000 симв.), `cdek.ru` (3663), `tochka.com` (10855),
  `modulbank.ru` (12000). Тексты в `cache/raw/`.
- Диагноз двух системных проблем по логам обхода:
  1. Таймаутные сайты (`salesap.ru`, `iskra.ru`, `b1.team` ~352 с,
     `ratek.su` 362 с) — JS-fallback рендерил все 10 страниц, хотя главная
     уже падала по timeout.
  2. Легитимные редиректы на другой домен отклонялись строгим фильтром:
     `yclients.com → yclients.ru`, `argustelecom.ru → argusit.ru`,
     `business.vk.com → vk.company`, `boxberry.ru → dostavka.yandex.ru`,
     `tinkoff.ru → tbank.ru`, `yakov.partners → yakovpartners.ru` (6 шт.).
- Исправления: `crawl_site_js` рендерит только главную; при её провале
  подстраницы не пробуем (максимум 3 страницы при успехе). Новый конфиг
  `JS_FOLLOW_REDIRECTS` (по умолчанию true) — редирект на другой домен
  принимается. `+3 теста, 61 passed in 0.87s`.
- Оставшиеся 18 `site_unavailable` по причинам: DNS не резолвится
  (`pledin.ru`, `tmhcompany.com`, `lpseverny.ru`), connection timeout
  (`salesap.ru`, `iskra.ru`, `b1.team`, `ratek.su`), connection refused
  (`bdo.ru`), 401 anti-bot (`dellin.ru`), SSL hostname mismatch
  (`ladomir.ru`), SSL handshake (`delobank.ru`), рендер без текста
  (`sovcombank.ru`).

## 2027-01-01 — Phase 1: JS-fallback через Playwright

- `js_fetch.py`: rendered DOM → видимый текст (`document.body.innerText`),
  Chromium headless, `domcontentloaded` + ожидание `networkidle`,
  проверка редиректа на чужой домен, лимит `MAX_TEXT_LENGTH`.
- `scraper.crawl_site_with_status`: при пустом статическом крауле включает
  JS-fallback, если `config.JS_FALLBACK=true`. Статический краул не тронут.
- `config.py`: `JS_FALLBACK` (env, по умолчанию true), `JS_TIMEOUT=30` секунд,
  `JS_MAX_PAGES=10`. Исправлен баг: Playwright timeout переводится в мс.
- `requirements.txt`: `playwright>=1.40`; Chromium 161 установлен через
  `playwright install chromium`.
- Живой прогон `cdek.ru` (был `site_unavailable`): **status=ok, 3663
  символа, 13.1 с**.
- Тесты `tests/test_js_fetch.py` (+7); старые scraper-тесты сделаны
  offline (`JS_FALLBACK=False`), чтобы не ходить в сеть.
  **58 passed in 0.76s**.
- Запущен обход всех 22 `site_unavailable` записей корпуса; результат —
  в секции выше («Обход 22 site_unavailable»).

## 2027-01-01 — `.venv` пересоздан (Phase 1, шаг 1)

- Старый `.venv`: Python 3.12.10 из `C:\polza-test\polza-outreach-ai\.venv`,
  интерпретатора 3.12 на машине нет (`py -0p`: только 3.13.17 и 3.11.9).
- Пересоздан: `py -3.11 -m venv .venv` → **Python 3.11.9**.
- Установлено: `requirements.txt` + `pytest` (добавлен в requirements как
  `pytest>=8.0`).
- Прогон: `.venv\Scripts\python.exe -m pytest tests -v` →
  **21 passed, 1 warning, in 0.69s** (warning — DeprecationWarning
  `strip_cdata` в bs4/lxml, не ошибка).

## 2027-01-01 — Phase 1: статусы + разделение кэша

- Новый модуль `status.py`: `ok`, `no_website`, `site_unavailable`,
  `no_contacts`, `refused`, `bad_json`, `llm_empty`, `error` +
  `annotate`, `worst` (худший статус этапа), `is_error_status`.
- `main.py`: каждая строка результата несёт `status`; итог — худший из
  этапов (crawl → contacts → LLM); финальная сводка `by status`.
- `llm.py`: результат несёт `_status`; отказ детектируется эвристикой
  (`detect_refusal` по маркерам в начале ответа, не-JSON), битый JSON
  после всех попыток → `bad_json`, пустой вход → `llm_empty`.
- `scraper.py`: `crawl_site_with_status(domain) -> (text, status)`;
  старый `crawl_site` — обёртка, API не изменился.
- `cache.py`: неймспейсы `cache/raw/` (краул) и `cache/llm/`
  (версионированный `llm_key`: домен|модель|prompt|schema|emails/noemails).
  `config.py`: `PROMPT_VERSION`/`SCHEMA_VERSION` = `v1`, `TIMEOUT` 5 → 15.
- `export_from_cache.py`: читает `cache/raw`, `cache/llm`, legacy плоский.
- Тесты: `tests/test_status_cache.py` (+13) → **34 passed in 0.72s**;
  импорты `main`, `collect_base`, `verify_mismatches`, `export_from_cache` — ok.

## 2027-01-01 — Phase 1: discovery (robots → sitemap → ссылки)

- `scraper.discover_urls(domain)`: `robots.txt` (`Sitemap:`) → `sitemap.xml`
  (до 3 файлов, fallback `/sitemap.xml`) → `<a href>` с главной.
  Только свой домен (фильтр после сбора — тест поймал `other.com/evil`
  из sitemap), без фрагментов/`mailto:`/ассетов, дедупликация, главная
  первой, приоритет contact/about/team, лимит `MAX_DISCOVERED_PAGES=12`.
- `crawl_site_with_status`: сначала discovery, затем `PAGES_TO_CHECK`
  как запасной вариант; повторных URL нет (set `tried`).
- Тесты `tests/test_discovery.py` (+5, с фейковым `fetch_html`, без сети):
  **39 passed in 0.67s**.

## 2027-01-01 — Phase 1: Pydantic-схема ответа LLM

- `schemas.CompanyAnalysis` — единственная форма ответа анализа
  (summary/industry/products/markets/ЛПР/personalization/confidence
  0.0–1.0). `SCHEMA_VERSION=v1` в `config.py` — версия формы.
- `llm.normalize_result`: приведение типов (`_coerce_*`, confidence
  клампится в [0, 1]) → `CompanyAnalysis.model_validate`;
  невалидный ответ → `empty_result()` (= `CompanyAnalysis().model_dump()`).
- `text[:9000]` в `analyze_company` убран: в LLM уходит весь краул
  (scraper ограничивает `MAX_TEXT_LENGTH=12000`).
- `requirements.txt`: `pydantic>=2.0`. Тесты `tests/test_schemas.py` (+6):
  **45 passed in 0.68s**.

## 2027-01-01 — Phase 1: golden-корпус (черновик)

- `golden/corpus.jsonl`: **50 записей** из `output/task1_companies.csv`
  (+ черновой анализ из `output/task2_personalized.csv`): email у 42,
  industry у 24. Все `verified: false` — черновик, не эталон.
- `golden/build_golden.py`: генератор (`--limit`, `--out`), форма записи
  `company/website/expected{email,mx_valid,industry,products,markets,
  decision_maker_*,personalization}/source/verified`.
- `golden/README.md`: ручная проверка сайтов глазами, метрики корпуса
  (валидность ≥95%, факты ≥90%, personalization ≥80%, refusal, время).
- Тесты `tests/test_golden.py` (+3): **48 passed in 0.66s**.

## 2027-01-01 — автоматическая верификация корпуса (ручная убрана)

- `config.py`: GLM полностью убрана — `BASE_URL=http://127.0.0.1:8080/v1`,
  `MODEL=qwen4-35b-a3b-stq` (env: `LLM_BASE_URL`/`LLM_MODEL`/`LLM_API_KEY`).
  Сервер жив, 17 моделей.
- `llm.judge_facts` + `_parse_judge`: второй проход, проверяет industry/
  products/markets/personalization по тексту; `supported` только при
  совпадении по смыслу.
- `golden/verify_auto.py`: raw-краул (cache/raw) → `extract_contacts` →
  `analyze_company` → `judge_facts`; `verified: true` при supported +
  email + industry; `source: auto:<model>+<judge>`, иначе `auto_note`.
- Прогон `--limit 5`: **3/5 верифицировано** (bitrix24, moysklad, kontur);
  amocrm и retailcrm не прошли: judge поймал markets и цифры в
  personalization, которых нет в тексте. Краул почищен от `sitemap.xml`
  (XML не должен попадать в текст анализа).
- Тесты `tests/test_judge.py` (+3): **51 passed in 0.72s**.

## 2027-01-01 — полный автоматический прогон корпуса (50 записей)

- Модели: extractor `mistral-5-nano`, judge `mistral-5-nano`; `.env`
  `LLM_MODEL=mistral-5-nano` (не коммитится).
- Итог: **24/50 verified**. Из 26 неверифицированных:
  **22 `site_unavailable`**, **4 judge unsupported** (в т.ч. amocrm/retailcrm
  по галлюцинациям markets/personalization).
- Среднее ~112 с на проверку; корпус сохраняется после каждой записи;
  повторный запуск пропускает `verified` (--force — пересчёт всех).
- Главный вывод: ограничение корпуса сейчас не качество LLM, а доступность
  сайтов. Discovery не решил 22 `site_unavailable` — нужен JS-fallback /
  anti-bot sling (Playwright) и separate crawl statuses.
- `verify_auto.py`: `--force`, пропуск verified, incremental write.

## 2027-01-01 — аудит исходного проекта

- Раздельные модули: сбор базы, скрапинг, извлечение email/MX, LLM-анализ,
  генерация писем, проверка task4 (`collect_base.py`, `scraper.py`,
  `extractor.py`, `llm.py`, `outreach.py`, `main.py`).
- JSON-mode, temperature 0 для анализа, ретраи, fallback, word-limit и
  плейсхолдер-валидация — в коде.
- JSON-кэш, параллельная обработка, priority email-адресов.
- 50 seed-компаний, 15 companies task4, результаты в `output/*.csv`.
- **21 smoke-тест: 21 passed** (актуальный прогон 2027-01-01, через uv —
  `.venv` сломан, см. ниже).
- README и честные ограничения.

## 2027-01-01 — измеренное состояние исходных данных

- Task1: 50 companies, 42 email, 42 MX, 8 manual check.
- Task2: 24/50 personalization; **21 `site unavailable`**.
- Task4: 5 mismatches, 0 corrected. Текущий CSV сделан со `skip-llm`,
  поэтому personalization=0 — не ошибка LLM.
- README содержит устаревшие цифры Task2 (20 / 22 rate limit).
- Часть email в Task1 — угаданные по шаблону; MX не подтверждает
  существование mailbox.
- `.venv` сломан после переноса: указывает на отсутствующий Python 3.12.
  Тесты прогонялись через uv.
- Git-репозитория в текущей директории не было — **инициализирован
  2027-01-01** (ветка `main`, remote пока не задан — см. `TODO.md`).

## 2027-01-01 — локальные модели (проверено вживую)

- Сервер `:8080/v1/models` — live, **17 моделей**; клиентский контекст
  131072; серверный ctx у части больше (Qwen4 163840, Gemma-26B 262144).
- GLM/Z.AI — **убрана из плана** (решение владельца 2027-01-01): бесплатная,
  но 429, `MAX_WORKERS` → 1, зависимость от чужого лимита. Основная —
  локальная модель на `:8080`.

### Smoke-прогон (один пример, не benchmark)

HNC Electric, `hnc.su`:

- Qwen4 STQ: ~22.3 с, валидный JSON, конкретная персонализация.
- Gemma 4 12B: ~27.9 с, good JSON, менее конкретно.
- Agent Venus: ~23.6 с, normal output.
- Qwen4 writer: ~25 с, 3 letters 91/90/76 words, validators passed.

Вывод предварительный: Qwen4 STQ — хороший default для exploratory
batch-анализа; решение на 20–50 fixed sites.

## 2027-01-01 — тест всех моделей на один вопрос

Файл: `C:\Basalt\Сравнение моделей.txt`. Один вопрос, text-only,
`--reasoning-effort high --reasoning-budget-tokens 16384`.

Измерено (время / tok/s / ≈ сгенерировано):

| Модель | Время | tok/s | ≈ токенов |
|---|---|---|---|
| gemma-4-26b-a4b-it | 19 с | 110.7 | ~2 100 |
| agent-venus-35b-uncensored | 49 с | 177.5 | ~8 700 |
| qwen4-35b-a3b-uncensored-vision | 3 мин | 158.3 | ~28 500 |
| muse-glimmer-1.5-unbound-3bpw-vision | 3 мин 30 с | 80.2 | ~16 800 |
| mistral-5-nano | 4 мин 7 с | 41.1 | ~10 200 |
| qwen3.8-flash-next | 4 мин 48 с | 62.1 | ~17 900 |

Выводы (подтверждены анализом теста):

- tok/s ≠ время до ответа: время — это в основном объём reasoning.
- Qwen4-uncensored-vision — самый цельный ответ (факты проекта,
  порядок надёжность → provenance → роутер).
- Muse 3bpw-vision — единственный нашёл сломанный `.venv` и 21 тест.
- Qwen3.8 — единственная подняла structured output, русское качество,
  SMTP ≠ MX, фазовую архитектуру.
- Venus — быстрый план, но русский код-свитчинг.
- Gemma-26B — самый короткий ответ, ноль фактов проекта (рамки, не анализ).
- Vision фактически не проверялся: все ответы text-only.
- Консенсус всех шести: compaction ≠ память; uncensored — гипотеза;
  vision — второй слой после Playwright; «бесплатно» ≠ «быстро»;
  сначала надёжность, потом роутер.

## 2027-01-01 — структура памяти проекта

- `WORKPLAN.md` (этот файл-индекс) + `docs/DONE.md` + `docs/TODO.md`
  + `docs/ROLES.md`. Шаблон для всех проектов — см. `ROLES.md` § «Протокол
  для всех проектов» и папку `C:\Users\Koc\Desktop\Сайты\Шаблон проекта\`.
