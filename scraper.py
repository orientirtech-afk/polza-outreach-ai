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

from config import (
    TIMEOUT, MAX_TEXT_LENGTH, USER_AGENT, PAGES_TO_CHECK, MAX_DISCOVERED_PAGES,
    JS_FALLBACK, HOME_TEXT_BUDGET, PAGE_TEXT_BUDGET,
)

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
    """Удаляем технические теги, оставляем читаемый текст.

    `footer` НЕ вырезаем: контакты компании (email, телефон) часто живут
    именно в подвале (диагностика 01.01: sollers-auto, pixonic, pecom —
    email был в raw-HTML, но вырезанный footer его прятал от экстрактора).
    Email-ы из `mailto:`-ссылок дописываются в конец текста: адрес может
    быть только в href, а текст ссылки — «Напишите нам».
    """
    soup = BeautifulSoup(html, "lxml")

    # Email-ы из mailto:-ссылок — реальные контакты, спрятанные в href.
    mailtos: list[str] = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.lower().startswith("mailto:"):
            email = href[len("mailto:"):].split("?")[0].strip()
            if email and email.lower() not in [m.lower() for m in mailtos]:
                mailtos.append(email)

    remove_tags = [
        "script", "style", "noscript", "svg",
        "nav", "form", "iframe",
    ]
    for tag in remove_tags:
        for el in soup.find_all(tag):
            el.decompose()

    text = " ".join(soup.stripped_strings)
    text = re.sub(r"\s+", " ", text)

    missing = [e for e in mailtos if e.lower() not in text.lower()]
    if missing:
        text = (text + " " if text else "") + "Email: " + ", ".join(missing)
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
# DISCOVERY (Phase 1)
# =========================
# Порядок: robots.txt (Sitemap:) -> sitemap.xml -> ссылки с главной.
# Только свой домен, без фрагментов и файлов; приоритет — contact/about/team.

_ASSET_SUFFIXES = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".pdf",
                   ".css", ".js", ".ico", ".xml", ".rss")
_PRIORITY_KEYWORDS = ("contact", "about", "team", "kontakt", "o-nas",
                      "o-kompanii", "company", "who", "mission")


def fetch_html(url: str) -> str | None:
    """Сырой HTML страницы (для robots/sitemap/ссылок) или None."""
    try:
        response = session.get(url, timeout=TIMEOUT, allow_redirects=True)
        response.raise_for_status()
        if get_domain(response.url) != get_domain(url):
            return None
        return response.text
    except Exception as e:
        logger.warning(f"Failed loading HTML {url}: {e}")
        return None


def _same_domain_url(base: str, href: str) -> str | None:
    """Абсолютный URL на тот же домен, без фрагментов/ассетов, иначе None."""
    if not href:
        return None
    url = urljoin(base, href.strip())
    if url.startswith(("mailto:", "tel:", "javascript:", "#")):
        return None
    url = url.split("#")[0]
    if get_domain(url) != get_domain(base):
        return None
    if url.lower().split("?")[0].endswith(_ASSET_SUFFIXES):
        return None
    return url.rstrip("/") or url


def _sitemaps_from_robots(robots_text: str) -> list[str]:
    urls = []
    for line in robots_text.splitlines():
        key, _, value = line.partition(":")
        if key.strip().lower() == "sitemap" and value.strip():
            urls.append(value.strip())
    return urls


def _urls_from_sitemap(xml_text: str) -> list[str]:
    soup = BeautifulSoup(xml_text, "lxml-xml")
    urls = []
    for loc in soup.find_all("loc"):
        if loc.string and loc.string.strip():
            urls.append(loc.string.strip())
    return urls


def _urls_from_homepage(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    found = []
    for a in soup.find_all("a", href=True):
        url = _same_domain_url(base_url, a["href"])
        if url and url != base_url.rstrip("/"):
            found.append(url)
    return found


def _prioritize(urls: list[str]) -> list[str]:
    """Сначала страницы с контактными/о-компании ключевыми словами."""
    def rank(url: str) -> int:
        low = url.lower()
        return 0 if any(k in low for k in _PRIORITY_KEYWORDS) else 1

    return sorted(urls, key=rank)  # stable: порядок внутри группы сохранён


def discover_urls(domain: str) -> list[str]:
    """
    Найти страницы сайта без фиксированного списка:
    robots.txt -> sitemap.xml -> ссылки с главной.
    Дедупликация, только свой домен, лимит MAX_DISCOVERED_PAGES.
    Возвращает URL-ы в порядке приоритета (главная — первой).
    """
    base_url = normalize_url(domain)
    home = base_url.rstrip("/")
    discovered: list[str] = [home]

    def add(urls):
        for u in urls:
            if u not in discovered:
                discovered.append(u)

    robots = fetch_html(urljoin(base_url, "/robots.txt"))
    sitemap_urls: list[str] = _sitemaps_from_robots(robots) if robots else []
    if not sitemap_urls:
        sitemap_urls = [urljoin(base_url, "/sitemap.xml")]
    for sm_url in sitemap_urls[:3]:
        xml = fetch_html(sm_url)
        if xml:
            add(_urls_from_sitemap(xml))

    html = fetch_html(home)
    if html:
        add(_urls_from_homepage(html, home))

    # Фильтр по домену для всех источников (sitemap может содержать чужие).
    rest = [u for u in discovered[1:] if get_domain(u) == get_domain(home)]
    rest = _prioritize(rest)[:MAX_DISCOVERED_PAGES]
    return [home] + rest


# =========================
# SITE CRAWLER
# =========================

def crawl_site_with_status(domain: str) -> tuple[str, str]:
    """
    Как crawl_site, но возвращает (текст, статус):
    `ok` — хотя бы одна страница загрузилась,
    `site_unavailable` — ни одна.

    Порядок: discovery (robots/sitemap/ссылки), затем PAGES_TO_CHECK
    как запасной вариант. Если статический краул не дал ничего —
    JS-fallback через Playwright (config.JS_FALLBACK).
    """
    from status import OK, SITE_UNAVAILABLE

    base_url = normalize_url(domain)
    tried: set[str] = set()
    collected = []

    def try_fetch(url: str) -> bool:
        """Загрузить страницу; False — когда общий бюджет текста исчерпан."""
        key = url.rstrip("/")
        if key in tried or url.lower().split("?")[0].endswith(".xml"):
            return True  # sitemap.xml — для discovery, не для текста анализа
        tried.add(key)
        text = fetch_page(url)
        if text:
            # Бюджет на страницу: первая (обычно главная) получает большой
            # отрезок под факты о компании, остальные — малый под контакты
            # и email. Иначе главная съедала все MAX_TEXT_LENGTH символов и
            # контакт-страницы отрезались (диагностика 01.01).
            budget = HOME_TEXT_BUDGET if not collected else PAGE_TEXT_BUDGET
            collected.append(f"SOURCE: {url}\nCONTENT: {text[:budget]}")
        return sum(len(b) for b in collected) < MAX_TEXT_LENGTH

    discovered = discover_urls(domain)
    for url in discovered:
        if not try_fetch(url):
            break

    for page in PAGES_TO_CHECK:
        if not try_fetch(urljoin(base_url, page.lstrip("/"))):
            break

    if not collected and JS_FALLBACK:
        from js_fetch import crawl_site_js

        js_text, js_status = crawl_site_js(domain, urls=discovered)
        if js_text:
            return js_text, OK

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
