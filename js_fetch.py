"""
JS-fallback краулер (Phase 1).

Используется ТОЛЬКО когда статический requests-краул не дал ни одной
страницы (`site_unavailable`). Playwright рендерит страницу Chromium-ом,
ждёт networkidle и берёт видимый текст из DOM.

Модель здесь не нужна: это детерминированный браузерный фолбэк. LLM
подключается позже, когда нужно извлечь факты из rendered-текста.
"""

import re
import logging

from config import (
    USER_AGENT, JS_TIMEOUT, JS_MAX_PAGES, MAX_TEXT_LENGTH, PAGES_TO_CHECK,
    JS_FOLLOW_REDIRECTS,
)
from scraper import normalize_url, get_domain

logger = logging.getLogger(__name__)


def _accept_redirect(url: str, final_url: str) -> bool:
    """Тот же домен — ок; другой домен — только если разрешены редиректы."""
    if get_domain(final_url) == get_domain(url):
        return True
    if not JS_FOLLOW_REDIRECTS:
        logger.warning(f"JS redirect to different domain (rejected): {url} -> {final_url}")
        return False
    logger.info(f"JS redirect accepted: {url} -> {final_url}")
    return True


def render_page(url: str, timeout: int | None = None) -> str | None:
    """Отрендерить одну страницу и вернуть видимый текст или None."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        logger.warning("Playwright not installed; JS fallback disabled")
        return None

    timeout = timeout or JS_TIMEOUT
    timeout_ms = timeout * 1000  # Playwright ждёт миллисекунды, config — секунды.
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                context = browser.new_context(
                    user_agent=USER_AGENT,
                    ignore_https_errors=True,
                )
                page = context.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                try:
                    page.wait_for_load_state("networkidle", timeout=timeout_ms)
                except Exception:
                    pass  # networkidle не обязателен: Many sites keep sockets open.
                text = page.evaluate("() => document.body ? document.body.innerText : ''")
                final_url = page.url
            finally:
                browser.close()
    except Exception as e:
        logger.warning(f"JS render failed {url}: {e}")
        return None

    if not _accept_redirect(url, final_url):
        return None

    text = re.sub(r"\s+", " ", (text or "").strip())
    return text[:MAX_TEXT_LENGTH] if text else None


def _candidate_urls(domain: str, urls: list[str] | None = None) -> list[str]:
    """Главная + discovered/static pages, без XML, дедуп, лимит JS_MAX_PAGES."""
    base_url = normalize_url(domain)
    home = base_url.rstrip("/")
    candidates = [home]
    for u in (urls or []):
        if u and u not in candidates:
            candidates.append(u)
    for page in PAGES_TO_CHECK:
        u = (base_url + page.lstrip("/")).rstrip("/")
        if u not in candidates:
            candidates.append(u)

    result = []
    for u in candidates:
        if u.lower().split("?")[0].endswith(".xml"):
            continue
        if get_domain(u) != get_domain(base_url):
            continue
        result.append(u)
        if len(result) >= JS_MAX_PAGES:
            break
    return result


def crawl_site_js(domain: str, urls: list[str] | None = None) -> tuple[str, str]:
    """
    JS-fallback обход: (текст, статус).

    Сначала только главная: если она не отрендерилась (timeout/SSL/anti-bot),
    подстраницы почти наверняка дадут то же — не тратим по 30 с на каждую.
    Если главная удалась, пробуем ещё до 2 страниц (итого максимум 3).
    """
    from status import OK, SITE_UNAVAILABLE

    candidates = _candidate_urls(domain, urls)
    home = candidates[0]
    home_text = render_page(home)
    if not home_text:
        return "", SITE_UNAVAILABLE

    collected = [f"SOURCE: {home}\nCONTENT: {home_text}"]
    for url in candidates[1:3]:
        text = render_page(url)
        if text:
            collected.append(f"SOURCE: {url}\nCONTENT: {text}")

    return "\n\n".join(collected)[:MAX_TEXT_LENGTH], OK