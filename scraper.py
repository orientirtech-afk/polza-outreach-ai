"""
Скрапер сайтов.

Логика:
1. Принимаем домен (например, 'example.com').
2. Нормализуем в 'https://example.com'.
3. Пробуем загрузить главную + типовые страницы (/about, /contacts, ...).
4. Из каждой страницы удаляем script/style/nav/footer, берём текст.
5. Склеиваем всё в один текстовый блок, обрезаем до MAX_TEXT_LENGTH.

Ограничения:
- статический HTML (BeautifulSoup). Если сайт на JS — частично теряем контент.
- Retry через urllib3 на 429/5xx.
"""

import re
import logging

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import TIMEOUT, MAX_TEXT_LENGTH, USER_AGENT, PAGES_TO_CHECK

logger = logging.getLogger(__name__)

# =========================
# HTTP CLIENT
# =========================

session = requests.Session()

retry_strategy = Retry(
    total=1,
    backoff_factor=1,
    status_forcelist=[429, 502, 503, 504],
    allowed_methods=["GET"],
)
adapter = HTTPAdapter(max_retries=retry_strategy)
session.mount("http://", adapter)
session.mount("https://", adapter)
session.headers.update({"User-Agent": USER_AGENT})


# =========================
# URL HELPERS
# =========================


def normalize_url(url: str) -> str:
    """'example.com' -> 'https://example.com'."""
    if not url:
        return ""
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def get_domain(url: str) -> str:
    """'https://www.example.com/about' -> 'example.com'."""
    if not url:
        return ""
    url = normalize_url(url)
    no_proto = re.sub(r"^https?://", "", url)
    no_www = no_proto.replace("www.", "", 1) if no_proto.startswith("www.") else no_proto
    return no_www.split("/")[0].split(":")[0].lower()


# =========================
# HTML CLEANING
# =========================


def clean_html(html: str) -> str:
    """Удаляем технические теги, оставляем читаемый текст."""
    soup = BeautifulSoup(html, "lxml")

    remove_tags = [
        "script", "style", "noscript", "svg",
        "footer", "nav", "form", "iframe",
    ]
    for tag in remove_tags:
        for el in soup.find_all(tag):
            el.decompose()

    text = " ".join(soup.stripped_strings)
    text = re.sub(r"\s+", " ", text)
    return text.strip()[:MAX_TEXT_LENGTH]


# =========================
# LOAD PAGE
# =========================


def fetch_page(url: str) -> str | None:
    """Грузим страницу, возвращаем очищенный текст или None."""
    try:
        response = session.get(url, timeout=TIMEOUT, allow_redirects=True)
        response.raise_for_status()
        # Если нас редиректнуло на другой домен — игнорируем.
        if get_domain(response.url) != get_domain(url):
            return None
        return clean_html(response.text)
    except Exception as e:
        logger.warning(f"Failed loading {url}: {e}")
        return None


# =========================
# SITE CRAWLER
# =========================


def crawl_site_with_status(domain: str) -> tuple[str, str]:
    """
    Как crawl_site, но возвращает (текст, статус):
    `ok` — хотя бы одна страница загрузилась,
    `site_unavailable` — ни одна.
    """
    from status import OK, SITE_UNAVAILABLE

    base_url = normalize_url(domain)
    collected = []

    for page in PAGES_TO_CHECK:
        url = urljoin(base_url, page.lstrip("/"))
        text = fetch_page(url)
        if text:
            collected.append(f"SOURCE: {url}\nCONTENT: {text}")

    if not collected:
        return "", SITE_UNAVAILABLE
    return "\n\n".join(collected)[:MAX_TEXT_LENGTH], OK


def crawl_site(domain: str) -> str:
    """
    Обходит главную + типовые подстраницы сайта.
    Возвращает склеенный текст (с метками SOURCE перед каждым блоком).
    """
    text, _status = crawl_site_with_status(domain)
    return text
