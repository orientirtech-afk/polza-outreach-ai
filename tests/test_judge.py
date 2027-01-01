"""Тесты judge: разбор ответа и порог верификации."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from llm import JUDGE_SYSTEM_PROMPT, _parse_judge


def test_judge_prompt_requires_subject_check():
    """Регрессия 01.01 (сверка 10%): судья пропускал персонализацию
    с неверным субъектом (тарифы клиента приписаны самой компании)."""
    assert "Субъект персонализации" in JUDGE_SYSTEM_PROMPT
    assert "не совпадает с компанией" in JUDGE_SYSTEM_PROMPT


def test_parse_judge_supported():
    assert _parse_judge('{"supported": true, "issues": []}') == {
        "supported": True, "issues": []}


def test_parse_judge_with_issues():
    v = _parse_judge('{"supported": false, "issues": ["no such product", ""]}')
    assert v["supported"] is False
    assert v["issues"] == ["no such product"]


def test_parse_judge_unparsable_is_not_supported():
    assert _parse_judge("Sorry, I cannot...")["supported"] is False
    assert _parse_judge("")["supported"] is False
    assert _parse_judge("[1, 2]")["supported"] is False
