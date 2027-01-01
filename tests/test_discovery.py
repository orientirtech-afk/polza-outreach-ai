"""Тесты discovery: robots.txt -> sitemap.xml -> ссылки с главной."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import scraper


def _fake_fetch_html(pages):
    def fake(url):
        return pages.get(url.rstrip("/") if url.endswith("/") and not url.endswith(".xml") else url)
    return fake


ROBOTS = "User-agent: *\nAllow: /\nSitemap: https://example.com/sitemap.xml\n"
SITEMAP = """<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://example.com/about</loc></url>
<url><loc>https://example.com/products</loc></url>
<url><loc>https://other.com/evil</loc></url>
</urlset>"""
HOMEPAGE = """<html><body>
<a href="/contacts">Контакты</a>
<a href="https://example.com/about">About</a>
<a href="https://example.com/logo.png">logo</a>
<a href="mailto:info@example.com">mail</a>
<a href="https://other.com/x">external</a>
<a href="/news">news</a>
</body></html>"""


def test_discover_from_robots_sitemap_and_homepage(monkeypatch):
    pages = {
        "https://example.com/robots.txt": ROBOTS,
        "https://example.com/sitemap.xml": SITEMAP,
        "https://example.com": HOMEPAGE,
    }
    monkeypatch.setattr(scraper, "fetch_html", _fake_fetch_html(pages))
    urls = scraper.discover_urls("example.com")

    assert urls[0] == "https://example.com"
    assert "https://example.com/contacts" in urls
    assert "https://example.com/about" in urls
    assert "https://example.com/products" in urls
    assert "https://example.com/news" in urls
    assert "https://other.com/evil" not in urls
    assert "https://other.com/x" not in urls
    assert not any(u.endswith(".png") for u in urls)
    # contacts/about — приоритетнее, чем products/news
    assert urls.index("https://example.com/contacts") < urls.index("https://example.com/news")


def test_discover_falls_back_to_default_sitemap(monkeypatch):
    pages = {"https://example.com/sitemap.xml": SITEMAP, "https://example.com": ""}
    monkeypatch.setattr(scraper, "fetch_html", _fake_fetch_html(pages))
    urls = scraper.discover_urls("example.com")
    assert "https://example.com/about" in urls


def test_discover_without_any_source_returns_home(monkeypatch):
    monkeypatch.setattr(scraper, "fetch_html", lambda url: None)
    assert scraper.discover_urls("example.com") == ["https://example.com"]


def test_crawl_uses_discovered_pages(monkeypatch):
    pages = {"https://example.com": HOMEPAGE}
    monkeypatch.setattr(scraper, "fetch_html", _fake_fetch_html(pages))
    fetched = []

    def fake_fetch_page(url):
        fetched.append(url)
        return f"text of {url}"

    monkeypatch.setattr(scraper, "fetch_page", fake_fetch_page)
    text, st = scraper.crawl_site_with_status("example.com")

    assert st == "ok"
    assert "https://example.com/contacts" in fetched
    assert "https://example.com/news" in fetched
    assert "text of https://example.com/contacts" in text


def test_crawl_dedupes_discovered_and_fixed_pages(monkeypatch):
    monkeypatch.setattr(scraper, "fetch_html", lambda url: None)
    calls = []

    def fake_fetch_page(url):
        calls.append(url)
        return "content"

    monkeypatch.setattr(scraper, "fetch_page", fake_fetch_page)
    scraper.crawl_site_with_status("example.com")
    assert len(calls) == len(set(calls))


def test_crawl_per_page_budget(monkeypatch):
    """Регрессия 01.01: огромная главная не должна отрезать контакт-страницы.

    Каждая страница возвращает 20000 символов; главная получает отрезок
    HOME_TEXT_BUDGET, остальные — PAGE_TEXT_BUDGET, поэтому страницы с
    контактами попадают в текст, а общий бюджет MAX_TEXT_LENGTH соблюдается.
    """
    import config

    pages = {"https://example.com": HOMEPAGE}
    monkeypatch.setattr(scraper, "fetch_html", _fake_fetch_html(pages))

    big = "x" * 20000
    monkeypatch.setattr(scraper, "fetch_page", lambda url: big)
    text, st = scraper.crawl_site_with_status("example.com")

    assert st == "ok"
    assert len(text) <= config.MAX_TEXT_LENGTH
    # Контакт-страница дошла до текста, несмотря на огромную главную.
    assert "SOURCE: https://example.com/contacts" in text
    # Отрезок главной не больше HOME_TEXT_BUDGET (плюс служебные метки).
    home_block = text.split("SOURCE:")[1].split("SOURCE:")[0]
    assert len(home_block) <= config.HOME_TEXT_BUDGET + 100
    # Остальные страницы — не больше PAGE_TEXT_BUDGET.
    contacts_block = text.split("SOURCE: https://example.com/contacts")[1]
    contacts_block = contacts_block.split("SOURCE:")[0]
    assert len(contacts_block) <= config.PAGE_TEXT_BUDGET + 100


def test_prioritize_contact_before_company_subpages():
    """Регрессия 01.01: /company/contacts/ выше /company/careers/.

    Обе страницы содержат «company», но контакт-страница должна идти
    раньше — иначе она не доходит до обхода при огранинном бюджете
    (кейс moysklad: careers-страницы съели бюджет до /company/contacts/).
    """
    urls = [
        "https://x.ru/company/careers/",
        "https://x.ru/company/contacts/",
        "https://x.ru/blog/",
    ]
    result = scraper._prioritize(urls)
    assert result.index("https://x.ru/company/contacts/") < \
        result.index("https://x.ru/company/careers/")
    assert result.index("https://x.ru/company/contacts/") < \
        result.index("https://x.ru/blog/")


def test_crawl_collects_emails_beyond_page_budget(monkeypatch):
    """Регрессия 01.01: email за пределами бюджета страницы всё равно
    должен дойти до текста через блок контактов.

    Кейс fbk: email на позиции 2328 в cleaned-тексте /contacts при бюджете
    страницы 2000 — блок страницы его обрезать, но сбор email до обрезки
    и блок контактов в конце текста спасают.
    """
    import config

    pages = {"https://example.com": HOMEPAGE}
    monkeypatch.setattr(scraper, "fetch_html", _fake_fetch_html(pages))

    # Страница с email за пределами PAGE_TEXT_BUDGET.
    filler = "y" * (config.PAGE_TEXT_BUDGET + 500)
    deep_email_page = filler + " Пишите нам: sale@corp.ru"

    def fake_fetch_page(url):
        if url == "https://example.com":
            return "Факты о компании. " * 50
        return deep_email_page

    monkeypatch.setattr(scraper, "fetch_page", fake_fetch_page)
    text, st = scraper.crawl_site_with_status("example.com")

    assert st == "ok"
    # Блок страницы contacts усечён до PAGE_TEXT_BUDGET, а email на позиции
    # ~2500 — в SOURCE-блок он НЕ попал. Но он дошёл через блок контактов.
    contacts_source = text.split("SOURCE: https://example.com/contacts")[1]
    contacts_source = contacts_source.split("SOURCE:")[0]
    assert "sale@corp.ru" not in contacts_source  # обрезан бюджетом страницы
    # Email дошёл до финального текста через блок контактов.
    assert "sale@corp.ru" in text
    assert "Контакты, найденные на страницах сайта" in text
    assert text.split("Контакты, найденные на страницах сайта")[-1].endswith(
        "sale@corp.ru")
