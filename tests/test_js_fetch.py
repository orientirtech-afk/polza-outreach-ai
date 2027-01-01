"""Тесты JS-fallback: без реального браузера, через monkeypatch."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import js_fetch
import scraper


def test_candidate_urls_dedupes_and_filters(monkeypatch):
    monkeypatch.setattr(js_fetch, "JS_MAX_PAGES", 10)
    urls = js_fetch._candidate_urls(
        "example.com",
        ["https://example.com/about", "https://other.com/x",
         "https://example.com/sitemap.xml"],
    )
    assert urls[0] == "https://example.com"
    assert "https://example.com/about" in urls
    assert "https://other.com/x" not in urls
    assert not any(u.endswith(".xml") for u in urls)
    # Главная не дублируется.
    assert urls.count("https://example.com") == 1


def test_candidate_urls_respects_limit(monkeypatch):
    monkeypatch.setattr(js_fetch, "JS_MAX_PAGES", 2)
    urls = js_fetch._candidate_urls("example.com", ["https://example.com/a",
                                                     "https://example.com/b"])
    assert len(urls) == 2
    assert urls == ["https://example.com", "https://example.com/a"]


def test_crawl_site_js_collects_rendered_text(monkeypatch):
    pages = {
        "https://example.com": "rendered home",
        "https://example.com/about": "rendered about",
    }
    monkeypatch.setattr(js_fetch, "render_page", lambda url: pages.get(url))
    text, st = js_fetch.crawl_site_js("example.com", urls=["https://example.com/about"])
    assert st == "ok"
    assert "rendered home" in text
    assert "rendered about" in text


def test_crawl_site_js_all_failed(monkeypatch):
    monkeypatch.setattr(js_fetch, "render_page", lambda url: None)
    text, st = js_fetch.crawl_site_js("example.com")
    assert text == "" and st == "site_unavailable"


def test_crawl_site_js_home_failure_skips_subpages(monkeypatch):
    calls = []

    def fake_render(url):
        calls.append(url)
        return None

    monkeypatch.setattr(js_fetch, "render_page", fake_render)
    text, st = js_fetch.crawl_site_js("example.com")
    assert text == "" and st == "site_unavailable"
    assert calls == ["https://example.com"]  # Не тратаим по 30 с на подстраницы.


def test_crawl_site_js_limits_to_three_pages(monkeypatch):
    calls = []

    def fake_render(url):
        calls.append(url)
        return f"text {url}"

    monkeypatch.setattr(js_fetch, "render_page", fake_render)
    text, st = js_fetch.crawl_site_js("example.com",
                                      urls=["https://example.com/a",
                                            "https://example.com/b",
                                            "https://example.com/c"])
    assert st == "ok"
    assert len(calls) == 3
    assert calls[0] == "https://example.com"


def test_accept_redirect_policy(monkeypatch):
    monkeypatch.setattr(js_fetch, "JS_FOLLOW_REDIRECTS", True)
    assert js_fetch._accept_redirect("https://a.ru", "https://b.ru") is True
    monkeypatch.setattr(js_fetch, "JS_FOLLOW_REDIRECTS", False)
    assert js_fetch._accept_redirect("https://a.ru", "https://b.ru") is False
    assert js_fetch._accept_redirect("https://a.ru", "https://www.a.ru/x") is True


def test_scraper_uses_js_fallback_only_on_static_failure(monkeypatch):
    monkeypatch.setattr(scraper, "fetch_html", lambda url: None)
    monkeypatch.setattr(scraper, "fetch_page", lambda url: None)
    monkeypatch.setattr(scraper, "JS_FALLBACK", True)

    called = []

    def fake_js(domain, urls=None):
        called.append((domain, urls))
        return "js text", "ok"

    monkeypatch.setattr(js_fetch, "crawl_site_js", fake_js)
    text, st = scraper.crawl_site_with_status("example.com")
    assert st == "ok" and text == "js text"
    assert called and called[0][0] == "example.com"


def test_scraper_does_not_use_js_fallback_when_static_ok(monkeypatch):
    monkeypatch.setattr(scraper, "fetch_html", lambda url: None)
    monkeypatch.setattr(scraper, "fetch_page", lambda url: "static text"
                        if url == "https://example.com" else None)
    monkeypatch.setattr(scraper, "JS_FALLBACK", True)

    def fail_js(domain, urls=None):
        raise AssertionError("JS fallback must not run when static crawl succeeded")

    monkeypatch.setattr(js_fetch, "crawl_site_js", fail_js)
    text, st = scraper.crawl_site_with_status("example.com")
    assert st == "ok" and "static text" in text


def test_scraper_respects_js_fallback_off(monkeypatch):
    monkeypatch.setattr(scraper, "fetch_html", lambda url: None)
    monkeypatch.setattr(scraper, "fetch_page", lambda url: None)
    monkeypatch.setattr(scraper, "JS_FALLBACK", False)
    text, st = scraper.crawl_site_with_status("example.com")
    assert text == "" and st == "site_unavailable"