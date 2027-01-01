"""Тесты Phase 1: Pydantic-схема CompanyAnalysis."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from llm import normalize_result, empty_result
from schemas import CompanyAnalysis


def test_schema_defaults_are_empty():
    d = CompanyAnalysis().model_dump()
    assert d["products"] == [] and d["markets"] == []
    assert d["confidence"] == 0.0
    assert d["industry"] is None


def test_empty_result_matches_schema():
    assert empty_result() == CompanyAnalysis().model_dump()


def test_normalize_valid_payload():
    r = normalize_result({
        "company_summary": " Делает прессы. ",
        "industry": " steel ",
        "products": ["presses", ""],
        "markets": ["RU"],
        "decision_maker_name": " Иван ",
        "personalization": "Вы производите прессы.",
        "confidence": "0.8",
    })
    assert r["company_summary"] == "Делает прессы."
    assert r["industry"] == "steel"
    assert r["products"] == ["presses"]
    assert r["markets"] == ["RU"]
    assert r["decision_maker_name"] == "Иван"
    assert r["confidence"] == 0.8


def test_normalize_wrong_types_fall_back_safely():
    r = normalize_result({
        "industry": "steel",
        "products": "not-a-list",
        "markets": None,
        "confidence": "not-a-number",
    })
    assert r["industry"] == "steel"
    assert r["products"] == [] and r["markets"] == []
    assert r["confidence"] == 0.0


def test_normalize_confidence_is_clamped():
    assert normalize_result({"confidence": 1.5})["confidence"] == 1.0
    assert normalize_result({"confidence": -0.2})["confidence"] == 0.0


def test_normalize_non_dict_is_empty():
    assert normalize_result(None) == empty_result()
    assert normalize_result("not a dict") == empty_result()
