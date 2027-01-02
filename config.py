"""
Конфигурация проекта Polza Outreach AI.

Все настройки в одном месте — LLM, скрапер, экстрактор, файлы.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Корень проекта — папка, где лежит config.py. Относительные пути к кэшу,
# output и логам разрешаются от него, а не от текущей рабочей директории:
# иначе запуск из другой папки фрагментирует кэш (каждый CWD — свой cache/).
PROJECT_ROOT = Path(__file__).resolve().parent


def _abs_path(p: str) -> str:
    """Абсолютный путь: относительные — от корня проекта."""
    path = Path(p)
    return str(path if path.is_absolute() else PROJECT_ROOT / path)

# =========================
# LLM
# =========================

# Локальный сервер Basalt (OpenAI-совместимый). GLM убрана 01.01.
# Переопределяется через .env: LLM_BASE_URL / LLM_MODEL / LLM_API_KEY.
API_KEY = os.getenv("LLM_API_KEY", "local")
BASE_URL = os.getenv("LLM_BASE_URL", "http://127.0.0.1:8080/v1")
# Решение владельца 02.01: основная рабочая модель — agent-venus-35b-uncensored
# (из суженного списка из 9 моделей; измеренный базис 01.01 — qwen4-35b-a3b-stq —
# в пуле как fallback-кандидат).
MODEL = os.getenv("LLM_MODEL", "agent-venus-35b-uncensored")

# Модели по ролям (Phase 2): смена модели — правка конфига/.env, не кода.
# Роли (docs/ROLES.md): extractor — извлечение фактов, judge — проверка
# фактов, writer — письма. Дефолты — решение владельца 02.01.
ROLE_MODELS = {
    "extractor": os.getenv("LLM_MODEL_EXTRACTOR", MODEL),
    "judge": os.getenv("LLM_MODEL_JUDGE", "mistral-5-nano"),
    "writer": os.getenv("LLM_MODEL_WRITER", MODEL),
}

# Сколько раз ретраить при ошибке LLM.
LLM_MAX_RETRIES = 5    # было 3

# Таймаут между ретраями (секунды).
LLM_RETRY_DELAY = 10    # было 3

# Версии для версионированного LLM-кэша (cache.llm_key). Менять при
# правке SYSTEM_PROMPT / формата ответа в llm.py.
PROMPT_VERSION = "v1"
SCHEMA_VERSION = "v1"

# =========================
# SCRAPER
# =========================

TIMEOUT = 15  # было 5: часть сайтов просто не успевала отвечать

# Максимум символов с одной страницы (для контроля токенов в LLM).
MAX_TEXT_LENGTH = 12000

# Параллельных воркеров в основном пайплайне.
# 1 — локальный сервер :8080 держит одну модель в VRAM и свапает остальные;
# параллельные запросы к разным моделям давали бы лишний swap. Если
# используете внешний API с высоким лимитом — поднимите до 5.
MAX_WORKERS = 1

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0 Safari/537.36"
)

# Discovery (Phase 1): сколько найденных страниц максимум обходить.
# 20 вместо 12: у крупных сайтов sitemap забит каталожными URL и ссылки с
# главной (включая контакт-страницы) обрезались лимитом (диагностика 01.01).
MAX_DISCOVERED_PAGES = 20

# Бюджет на страницу в пределах общего MAX_TEXT_LENGTH: первая страница
# (главная) получает большой отрезок — факты о компании, остальные — малый —
# контакты, email, ЛПР. Без этого главная съедала все 12000 символов и
# контакт-страницы отрезались целиком (диагностика 01.01: mindbox, fbk,
# sollers-auto, pecom — email был на сайте, но не доходил до текста).
HOME_TEXT_BUDGET = 6000
PAGE_TEXT_BUDGET = 2000

# JS-fallback (Phase 1): Playwright, только если статический краул дал пусто.
# Вкл/выкл через .env: JS_FALLBACK=true/false; таймаут страницы: JS_TIMEOUT.
JS_FALLBACK = os.getenv("JS_FALLBACK", "true").lower() in ("1", "true", "yes")
JS_TIMEOUT = int(os.getenv("JS_TIMEOUT", "30"))
JS_MAX_PAGES = int(os.getenv("JS_MAX_PAGES", "10"))
# Легитимный редирект официального сайта на другой домен (tinkoff.ru ->
# tbank.ru, yclients.com -> yclients.ru) считаем успехом, а не ошибкой.
JS_FOLLOW_REDIRECTS = os.getenv("JS_FOLLOW_REDIRECTS", "true").lower() in ("1", "true", "yes")

# Страницы сайта, которые пробуем загрузить.
# Заказ важен: первые — самые информативные для анализа ЛПР.
PAGES_TO_CHECK = [
    "",
    "/about",
    "/o-kompanii",
    "/o-nas",
    "/contacts",
    "/kontakty",
    "/contact",
    "/team",
]

# =========================
# OUTREACH / ПИСЬМА
# =========================

# Жёсткий лимит слов в теле письма.
EMAIL_MAX_WORDS = 120

# Запас на ретраи (если длина чуть выше — переписываем).
EMAIL_MAX_WORDS_HARD = 130

# =========================
# ФАЙЛЫ
# =========================

# Входные данные.
INPUT_FILE_TASK1 = "task1_companies.csv"          # 50 собранных компаний
INPUT_FILE_TASK4 = "task4_input.csv"              # 15 компаний от Polza

# Выходные данные (OUTPUT_DIR — абсолютный, от корня проекта).
OUTPUT_DIR = _abs_path(os.getenv("OUTPUT_DIR", "output"))
OUTPUT_FILE_TASK1 = "output/task1_personalized.csv"
OUTPUT_FILE_TASK4 = "output/task4_verified.csv"

# Служебные (абсолютные: от корня проекта, а не от CWD).
CACHE_DIR = _abs_path(os.getenv("CACHE_DIR", "cache"))
LOG_FILE = _abs_path(os.getenv("LOG_FILE", "logs/run.log"))

# =========================
# ПРИОРИТЕТ EMAIL-АДРЕСОВ
# =========================

# Порядок поиска: чем выше — тем релевантнее для холодного B2B-письма.
EMAIL_PRIORITY = [
    # персональные (ЛПР)
    "ceo", "director", "founder", "owner", "managing",
    # продажи
    "sales", "sale", "bd", "business", "kommercheskiy", "komdir",
    # маркетинг/партнёрство
    "marketing", "pr", "partners",
    # общие
    "office", "contact", "info",
    # последнее
    "support", "mail",
]
