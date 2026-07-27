"""
Конфигурация проекта Polza Outreach AI.

Все настройки в одном месте — LLM, скрапер, экстрактор, файлы.

=== АДАПТАЦИЯ ПОД ДРУГОЙ ПРОВАЙДЕР ===
Проект использует OpenAI-совместимый SDK (библиотека `openai`).
Поддерживается любой провайдер с OpenAI-совместимым API:
  - Z.AI (по умолчанию)
  - OpenAI
  - Anthropic (через OpenAI-compatible прокси)
  - DeepSeek
  - Qwen (through DashScope)
  - Ollama (локальные модели)
  - LM Studio
  - Любой кастомный эндпоинт

Для переключения провайдера достаточно изменить 3 значения ниже:
  API_KEY, BASE_URL, MODEL (и SEARCH_MODEL при необходимости).

Примеры:
  OpenAI:
    API_KEY = os.getenv("OPENAI_API_KEY")
    BASE_URL = "https://api.openai.com/v1/"
    MODEL = "gpt-4o-mini"
    SEARCH_MODEL = "gpt-4o-mini"  # web_search: не поддерживается, fallback в analyse_company

  DeepSeek:
    API_KEY = os.getenv("DEEPSEEK_API_KEY")
    BASE_URL = "https://api.deepseek.com/v1/"
    MODEL = "deepseek-chat"
    SEARCH_MODEL = "deepseek-chat"

  Ollama (локально):
    API_KEY = "ollama"
    BASE_URL = "http://localhost:11434/v1/"
    MODEL = "qwen2.5-coder:7b"
    SEARCH_MODEL = "qwen2.5-coder:7b"  # web_search: не поддерживается

  LM Studio (локально):
    API_KEY = "lm-studio"
    BASE_URL = "http://localhost:1234/v1/"
    MODEL = "deepseek-r1-distill-qwen-7b"
    SEARCH_MODEL = "deepseek-r1-distill-qwen-7b"

ВАЖНО: web_search (tools=[{"type": "web_search"}]) поддерживается
только в Z.AI API. Для других провайдеров web_search fallback
автоматически отключается — см. USE_WEB_SEARCH ниже.

=== JSON-mode ===
response_format={"type": "json_object"} поддерживается в большинстве
OpenAI-совместимых моделей. Если модель не поддерживает JSON-mode —
уберите response_format из llm.py и outreach.py (модель всё равно
возвращает JSON благодаря промпту).
"""

import os
from dotenv import load_dotenv

load_dotenv()

# =========================
# LLM — провайдер
# =========================

# API-ключ. Для локальных моделей (Ollama, LM Studio) можно указать
# произвольное значение — они не проверяют ключ.
API_KEY = os.getenv("ZAI_API_KEY")

# Эндпоинт API (OpenAI-совместимый).
# Замените на эндпоинт нужного провайдера (см. примеры выше).
BASE_URL = "https://api.z.ai/api/paas/v4/"

# Основная модель.
# Используется для анализа текста сайта и генерации цепочки писем.
MODEL = "glm-4.7-flash"

# Модель для web-search fallback (если основной сайт не отпарсился).
# Встроенный web_search (tools=[{"type": "web_search"}]) — фича Z.AI API.
# Для других провайдеров: укажите ту же модель, что и MODEL — web_search
# будет автоматически отключён флагом USE_WEB_SEARCH ниже.
SEARCH_MODEL = "glm-4.5-flash"

# Включить ли web_search fallback для JS/anti-bot сайтов.
# True — только если провайдер поддерживает встроенный web_search (Z.AI).
# False — для всех остальных провайдеров (OpenAI, DeepSeek, Ollama и т.д.)
# веб-поиск будет пропущен, LLM-анализ вернёт пустой результат.
USE_WEB_SEARCH = True

# Сколько раз ретраить при ошибке LLM.
LLM_MAX_RETRIES = 5

# Таймаут между ретраями (секунды).
LLM_RETRY_DELAY = 5

# =========================
# SCRAPER
# =========================

TIMEOUT = 5

# Максимум символов с одной страницы (для контроля токенов в LLM).
MAX_TEXT_LENGTH = 12000

# Параллельных воркеров в основном пайплайне.
# 1 — чтобы не упираться в rate limit на бесплатных тарифах (Z.AI glm-4.7-flash
# чувствителен к RPS). Если используете платный API с высоким лимитом —
# поднимите до 5–8.
MAX_WORKERS = 1

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0 Safari/537.36"
)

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

# Выходные данные.
OUTPUT_DIR = "output"
OUTPUT_FILE_TASK1 = "output/task1_personalized.csv"
OUTPUT_FILE_TASK4 = "output/task4_verified.csv"

# Служебные.
CACHE_DIR = "cache"
LOG_FILE = "logs/run.log"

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
