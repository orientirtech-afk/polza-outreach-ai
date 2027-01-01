"""Тесты генератора golden-корпуса."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "golden"))

from build_golden import build_records
from verify_auto import select_indexes


def test_select_indexes_skips_only_uncached_crawl_failures(monkeypatch):
    import verify_auto

    rows = [
        {"website": "a.ru", "verified": False},                    # нет auto_note
        {"website": "b.ru", "verified": False,
         "auto_note": "crawl: site_unavailable"},                  # мёртвый, без кэша
        {"website": "c.ru", "verified": False,
         "auto_note": "crawl: site_unavailable"},                  # восстановлен, кэш есть
        {"website": "d.ru", "verified": True},                     # уже верифицирован
        {"website": "e.ru", "verified": False,
         "auto_note": "judge: unsupported facts"},                 # судья, не краул
    ]
    monkeypatch.setattr(verify_auto, "_has_raw_text",
                        lambda r: r["website"] == "c.ru")
    assert select_indexes(rows) == [0, 1, 2, 4]
    assert select_indexes(rows, skip_unavailable=True) == [0, 2, 4]
    assert select_indexes(rows, force=True) == [0, 1, 2, 3, 4]
    assert select_indexes(rows, limit=1) == [0]


def test_build_records_merges_task2_draft():
    task1 = [{"company": "Acme", "website": "acme.com", "email": "sales@acme.com",
              "mx_valid": "True"}]
    task2 = {"acme.com": {"industry": "steel", "products": "presses, molds",
                          "markets": "RU, KZ", "decision_maker_name": " Ivan ",
                          "personalization": "Делаете прессы."}}
    [rec] = build_records(task1, task2)
    assert rec["company"] == "Acme"
    assert rec["expected"]["email"] == "sales@acme.com"
    assert rec["expected"]["mx_valid"] is True
    assert rec["expected"]["industry"] == "steel"
    assert rec["expected"]["products"] == ["presses", "molds"]
    assert rec["expected"]["markets"] == ["RU", "KZ"]
    assert rec["expected"]["decision_maker_name"] == "Ivan"
    assert rec["verified"] is False
    assert rec["source"] == "task1+task2 draft"


def test_build_records_without_task2():
    [rec] = build_records(
        [{"company": "Beta", "website": "beta.io", "email": "", "mx_valid": "False"}], {})
    assert rec["expected"]["email"] is None
    assert rec["expected"]["mx_valid"] is False
    assert rec["expected"]["industry"] is None
    assert rec["source"] == "task1"


def test_build_records_skips_rows_without_website():
    assert build_records([{"company": "X", "website": ""}], {}) == []
    assert build_records([{"company": "X"}], {}) == []
