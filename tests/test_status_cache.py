"""Тесты Phase 1: статусы, разделение кэша raw/llm, refusal-детект."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import cache
import status
from llm import detect_refusal, normalize_result
import scraper


# =========================
# status
# =========================

def test_annotate_sets_status_and_error():
    r = status.annotate({"company": "X"}, status.SITE_UNAVAILABLE, "site unavailable")
    assert r["status"] == "site_unavailable"
    assert r["error"] == "site unavailable"


def test_annotate_without_error_keeps_no_error_key():
    r = status.annotate({}, status.OK)
    assert r["status"] == "ok"
    assert "error" not in r


def test_worst_prefers_severe():
    assert status.worst(status.OK, status.NO_CONTACTS) == "no_contacts"
    assert status.worst(status.OK, status.REFUSED, status.NO_CONTACTS) == "refused"
    assert status.worst(status.SITE_UNAVAILABLE, status.ERROR) == "error"
    assert status.worst("unknown") == "error"


def test_is_error_status():
    assert status.is_error_status(status.ERROR)
    assert status.is_error_status(status.NO_WEBSITE)
    assert status.is_error_status(status.SITE_UNAVAILABLE)
    assert not status.is_error_status(status.OK)
    assert not status.is_error_status(status.REFUSED)


# =========================
# cache: namespaces & versioning
# =========================

def test_cache_namespaces_are_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", str(tmp_path))
    cache.save("example.com", {"text": "raw"}, namespace="raw")
    cache.save("example.com", {"industry": "x"}, namespace="llm")
    assert cache.load("example.com", namespace="raw") == {"text": "raw"}
    assert cache.load("example.com", namespace="llm") == {"industry": "x"}
    assert (tmp_path / "raw").is_dir() and (tmp_path / "llm").is_dir()


def test_cache_default_namespace_is_raw(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", str(tmp_path))
    cache.save("example.com", {"text": "raw"})
    assert cache.load("example.com") == {"text": "raw"}
    assert cache.load("example.com", namespace="llm") is None


def test_cache_unknown_namespace_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", str(tmp_path))
    try:
        cache.save("example.com", {}, namespace="bogus")
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_llm_key_changes_with_model_and_prompt():
    base = cache.llm_key("www.Example.com", "glm-4.7-flash", "v1", "v1", True)
    assert cache.llm_key("example.com", "glm-4.7-flash", "v1", "v1", True) == base
    assert cache.llm_key("example.com", "other", "v1", "v1", True) != base
    assert cache.llm_key("example.com", "glm-4.7-flash", "v2", "v1", True) != base
    assert cache.llm_key("example.com", "glm-4.7-flash", "v1", "v2", True) != base
    assert cache.llm_key("example.com", "glm-4.7-flash", "v1", "v1", False) != base


# =========================
# llm helpers
# =========================

def test_detect_refusal():
    assert detect_refusal("I'm sorry, I cannot help with that.")
    assert detect_refusal("As an AI language model, ...")
    assert not detect_refusal('{"industry": "steel"}')
    assert not detect_refusal("")


def test_normalize_result_keeps_shape():
    r = normalize_result({"industry": " steel ", "products": ["presses"], "confidence": "0.8"})
    assert r["industry"] == "steel"
    assert r["products"] == ["presses"]
    assert r["confidence"] == 0.8
    assert r["personalization"] is None


# =========================
# scraper status
# =========================

def test_crawl_site_with_status_all_failed(monkeypatch):
    monkeypatch.setattr(scraper, "fetch_html", lambda url: None)
    monkeypatch.setattr(scraper, "fetch_page", lambda url: None)
    monkeypatch.setattr(scraper, "JS_FALLBACK", False)
    text, st = scraper.crawl_site_with_status("example.com")
    assert text == "" and st == "site_unavailable"


def test_crawl_site_with_status_partial_ok(monkeypatch):
    monkeypatch.setattr(scraper, "fetch_html", lambda url: None)
    monkeypatch.setattr(scraper, "JS_FALLBACK", False)
    calls = {"n": 0}

    def fake_fetch(url):
        calls["n"] += 1
        return "hello" if calls["n"] == 1 else None

    monkeypatch.setattr(scraper, "fetch_page", fake_fetch)
    text, st = scraper.crawl_site_with_status("example.com")
    assert st == "ok" and "hello" in text


def test_crawl_site_wrapper_returns_text_only(monkeypatch):
    monkeypatch.setattr(scraper, "fetch_html", lambda url: None)
    monkeypatch.setattr(scraper, "JS_FALLBACK", False)
    monkeypatch.setattr(scraper, "fetch_page", lambda url: "content" if url.endswith("/") or url == "https://example.com" else None)
    assert isinstance(scraper.crawl_site("example.com"), str)
