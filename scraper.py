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
from extractor import extract_emails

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
    Все email-ы страницы (видимый текст + `mailto:`-ссылки) дописываются в
    конец текста с резервом места: адрес может быть только в href, а текст
    ссылки — «Напишите нам»; резерв не даёт обрезам унести глубокие контакты.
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

    # Все email-ы страницы: видимый текст (включая обфусцированные) + mailto-
    # ссылки. Резервируем место в конце под контакты: финальный обрез
    # [:MAX_TEXT_LENGTH] не должен уносить контакты, лежащие глубоко в тексте
    # (диагностика 01.01: carrotquest — видимый текст 28667 символов, email
    # за пределами обрезки; раньше дописанный в конец контакт срезался же
    # обрезом и терялся).
    all_emails = extract_emails(text)
    for m in mailtos:
        if m.lower() not in [e.lower() for e in all_emails]:
            all_emails.append(m)

    if all_emails:
        appendix = "Email: " + ", ".join(all_emails)
        room = max(0, MAX_TEXT_LENGTH - len(appendix) - 1)
        text = text[:room] + " " + appendix
    else:
        text = text[:MAX_TEXT_LENGTH]
    return text.strip()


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
# Ранжирование discovery-страниц (диагностика 01.01). Точные контакт-
# страницы — наивысший приоритет: именно там email. Раньше «company» лежал
# в одном приоритете с «contact», и у moysklad страницы /company/careers/
# стояли раньше /company/contacts/ — контакт-страница не доходила до обхода
# (бюджет текста хватал только на ~3 подстраницы). Теперь: контакт > о-компании
# > всё остальное.
_CONTACT_KEYWORDS = ("contact", "kontakty", "kontakt", "contato")
_ABOUT_KEYWORDS = ("about", "o-nas", "o-kompanii", "team", "mission",
                   "company", "who")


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
    """Страницы сайта по приоритету для обхода: контакт > о-компании > прочее.

    Контакт-страницы (там email) — ранг 0, «о компании»/команда — ранг 1,
    всё остальное — ранг 2. Внутри ранга порядок сохраняется (stable).
    """
    def rank(url: str) -> int:
        low = url.lower()
        if any(k in low for k in _CONTACT_KEYWORDS):
            return 0
        if any(k in low for k in _ABOUT_KEYWORDS):
            return 1
        return 2

    return sorted(urls, key=rank)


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
    site_emails: list[str] = []       # email со всех страниц (в порядке обхода)
    site_email_set: set[str] = set()  # дедупликация без учёта регистра

    def try_fetch(url: str) -> bool:
        """Загрузить страницу; False — когда общий бюджет текста исчерпан."""
        key = url.rstrip("/")
        if key in tried or url.lower().split("?")[0].endswith(".xml"):
            return True  # sitemap.xml — для discovery, не для текста анализа
        tried.add(key)
        text = fetch_page(url)
        if text:
            # Email-ы собираем из ПОЛНОГО текста страницы (до обрезки бюджетом):
            # контакты не должны теряться, если блок страницы усекается
            # (диагностика 01.01: fbk — email на позиции 2328 при бюджете
            # 2000; pecom/i-media — email дописан в конец главной за 6000).
            for email in extract_emails(text):
                if email.lower() not in site_email_set:
                    site_email_set.add(email.lower())
                    site_emails.append(email)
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

    # Блок контактов в конце: email-ы, найденные на страницах сайта.
    # Страховка от обрезки бюджетом — даже если страница усечена, email-ы
    # доходят до текста и до экстрактора/верификатора (extract_contacts
    # выберет лучший на домене компании). Резервируем место, чтобы блок
    # контактов не срезался финальным обрезом.
    full = "\n\n".join(collected)
    contacts_line = ""
    if site_emails:
        contacts_line = ("\n\nКонтакты, найденные на страницах сайта "
                         f"({get_domain(domain)}): " + ", ".join(site_emails))
        room = MAX_TEXT_LENGTH - len(contacts_line)
        if len(full) > room:
            full = full[:room]
    return (full + contacts_line)[:MAX_TEXT_LENGTH], OK


def crawl_site(domain: str) -> str:
    """
    Обходит главную + типовые подстраницы сайта.
    Возвращает склеенный текст (с метками SOURCE перед каждым блоком).
    """
    text, _status = crawl_site_with_status(domain)
    return text
