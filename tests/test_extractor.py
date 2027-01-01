"""
Smoke-тесты для extractor.py и scraper.py.

Запуск:
    pip install pytest
    pytest tests/ -v
"""

import sys
import os
from pathlib import Path

# Добавляем корень проекта в PYTHONPATH.
sys.path.insert(0, str(Path(__file__).parent.parent))

from extractor import (
    extract_emails,
    choose_best_email,
    email_matches_domain,
    check_mx,
    extract_contacts,
)


# =========================
# extract_emails
# =========================


def test_extract_emails_empty():
    assert extract_emails("") == []
    assert extract_emails(None) == []


def test_extract_emails_finds_valid():
    text = "Свяжитесь с нами: sales@realdomain.ru или ceo@realdomain.ru"
    emails = extract_emails(text)
    assert "sales@realdomain.ru" in emails
    assert "ceo@realdomain.ru" in emails


def test_extract_emails_dedup_case_insensitive():
    text = "Sales@RealDomain.ru и sales@realdomain.ru — один и тот же."
    emails = extract_emails(text)
    assert len(emails) == 1
    assert emails[0] == "sales@realdomain.ru"


def test_extract_emails_filters_junk():
    text = "your@email.com example@example.ru nobody@example.com real@realdomain.ru"
    emails = extract_emails(text)
    assert "real@realdomain.ru" in emails
    assert "your@email.com" not in emails
    assert "example@example.ru" not in emails


def test_extract_emails_obfuscated_brackets():
    """Регрессия 01.01: «pr [at] 1c-bitrix [dot] ru» не ловился regex'ом."""
    text = "Пишите pr [at] 1c-bitrix [dot] ru или sale (at) fbk (dot) ru"
    emails = extract_emails(text)
    assert "pr@1c-bitrix.ru" in emails
    assert "sale@fbk.ru" in emails


def test_extract_emails_obfuscated_spaces():
    text = "По вопросам поддержки: info at mindbox dot ru"
    emails = extract_emails(text)
    assert "info@mindbox.ru" in emails


def test_extract_emails_obfuscated_and_plain_together():
    text = "sales@corp.ru и поддержка: help [at] corp [dot] ru"
    emails = extract_emails(text)
    assert emails == ["sales@corp.ru", "help@corp.ru"]


# =========================
# choose_best_email
# =========================


def test_choose_best_email_none():
    assert choose_best_email([]) is None
    assert choose_best_email(None) is None


def test_choose_best_email_priority_ceo():
    emails = ["info@x.ru", "sales@x.ru", "ceo@x.ru"]
    assert choose_best_email(emails) == "ceo@x.ru"


def test_choose_best_email_priority_sales():
    emails = ["info@x.ru", "sales@x.ru"]
    assert choose_best_email(emails) == "sales@x.ru"


def test_choose_best_email_fallback_first():
    """Если приоритетных нет — берём первый."""
    emails = ["marketing@x.ru", "hr@x.ru"]
    assert choose_best_email(emails) in emails


# =========================
# email_matches_domain
# =========================


def test_email_matches_domain_exact():
    assert email_matches_domain("sales@example.com", "example.com")


def test_email_matches_domain_with_www():
    assert email_matches_domain("sales@example.com", "www.example.com")


def test_email_matches_domain_with_protocol():
    assert email_matches_domain("sales@example.com", "https://example.com")


def test_email_matches_domain_mismatch():
    assert not email_matches_domain("sales@foo.com", "example.com")


def test_email_matches_domain_empty():
    assert not email_matches_domain("", "example.com")
    assert not email_matches_domain("sales@example.com", "")


# =========================
# extract_contacts
# =========================


def test_extract_contacts_with_hint_domain():
    """Если есть подсказка домена — приоритет ему."""
    text = "info@realdomain.ru sales@other.ru"
    contacts = extract_contacts(text, hint_domain="realdomain.ru")
    assert contacts["email"] == "info@realdomain.ru"


def test_extract_contacts_no_emails():
    contacts = extract_contacts("no emails here")
    assert contacts["email"] is None
    assert contacts["mx_valid"] is False
    assert contacts["emails_found"] == []


# =========================
# check_mx (network)
# =========================


def test_check_mx_real_domain():
    """Реальный домен google.com точно имеет MX."""
    assert check_mx("test@gmail.com")


def test_check_mx_invalid_domain():
    assert not check_mx("test@this-domain-definitely-not-exists-xyz.com")


def test_check_mx_empty():
    assert not check_mx("")
    assert not check_mx(None)
    assert not check_mx("not-an-email")


# =========================
# scraper helpers
# =========================


from scraper import normalize_url, get_domain, clean_html


def test_normalize_url():
    assert normalize_url("example.com") == "https://example.com"
    assert normalize_url("http://example.com") == "http://example.com"
    assert normalize_url("https://example.com") == "https://example.com"
    assert normalize_url("") == ""


def test_get_domain():
    assert get_domain("https://example.com/path") == "example.com"
    assert get_domain("https://www.example.com/path") == "example.com"
    assert get_domain("example.com") == "example.com"
    assert get_domain("") == ""


def test_clean_html_strips_scripts():
    html = """
    <html>
        <body>
            <script>alert(1)</script>
            <style>.x { color: red; }</style>
            <nav>Menu</nav>
            <footer>support@corp.ru</footer>
            <p>Hello World</p>
        </body>
    </html>
    """
    text = clean_html(html)
    assert "Hello World" in text
    assert "alert" not in text
    assert "Menu" not in text
    # footer НЕ вырезается: контакты компании часто в подвале (01.01).
    assert "support@corp.ru" in text


def test_clean_html_keeps_footer_contacts():
    """Регрессия 01.01: email в footer терялся, экстрактор его не видел."""
    html = ("<html><body><p>Текст компании</p>"
            "<footer><a href='/partners'>Партнёры</a> info@corp.ru</footer>"
            "</body></html>")
    text = clean_html(html)
    assert "info@corp.ru" in text


def test_clean_html_appends_mailto_emails():
    """Email только в href mailto:-ссылки — должен попасть в текст."""
    html = ("<html><body><p>Напишите нам</p>"
            "<a href='mailto:sales@corp.ru'>Форма связи</a></body></html>")
    text = clean_html(html)
    assert "sales@corp.ru" in text
