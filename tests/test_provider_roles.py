"""Тесты единого provider и моделей по ролям (Phase 2).

Критерий из TODO: смена модели — правка конфига, не кода. Здесь:
- ROLE_MODELS — дефолты по ролям;
- analyze_company/judge_facts/generate_sequence принимают model и
  по умолчанию берут роль (не глобальный MODEL);
- клиент создаётся через provider.make_client (BASE_URL из config).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import config
import llm
import outreach
import provider
from config import ROLE_MODELS


_ANALYSIS_JSON = json.dumps({
    "company_summary": "Компания делает X.",
    "industry": "IT",
    "products": ["X"],
    "markets": ["Россия"],
    "decision_maker_name": None,
    "decision_maker_position": None,
    "personalization": "Вы делаете X.",
    "confidence": 0.5,
})

_EMAIL_BLOCK = {"subject": "Тема", "body": "{{персонализация}} Короткий текст письма."}
_EMAILS_JSON = json.dumps({
    "email_1": _EMAIL_BLOCK,
    "email_2": {"subject": "Re: Тема", "body": "Короткий follow-up текст."},
    "email_3": {"subject": "Закрытие", "body": "Короткий прощальный текст."},
})


def _fake_client(captured: dict, content: str):
    """Клиент, перехватывающий kwargs completions.create и отдающий content."""

    class Completions:
        def create(self, **kwargs):
            captured.update(kwargs)

            class Msg:
                pass

            msg = Msg()
            msg.content = content

            class Choice:
                pass

            choice = Choice()
            choice.message = msg

            class Resp:
                pass

            resp = Resp()
            resp.choices = [choice]
            return resp

    class Chat:
        completions = Completions()

    class Client:
        pass

    client = Client()
    client.chat = Chat()
    return client


def test_role_models_defaults():
    """Дефолты ролей: extractor/writer — MODEL из конфига, judge — mistral."""
    assert ROLE_MODELS["extractor"] == config.MODEL
    assert ROLE_MODELS["judge"] == "mistral-5-nano"
    assert ROLE_MODELS["writer"] == config.MODEL


def test_analyze_company_uses_extractor_role(monkeypatch):
    captured = {}
    monkeypatch.setattr(llm, "client", _fake_client(captured, _ANALYSIS_JSON))
    result = llm.analyze_company("текст сайта")
    assert captured["model"] == ROLE_MODELS["extractor"]
    assert result["_status"] == "ok"


def test_analyze_company_model_param(monkeypatch):
    captured = {}
    monkeypatch.setattr(llm, "client", _fake_client(captured, _ANALYSIS_JSON))
    llm.analyze_company("текст сайта", model="test-extractor")
    assert captured["model"] == "test-extractor"


def test_judge_facts_uses_judge_role(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        llm, "client",
        _fake_client(captured, '{"supported": true, "issues": []}'))
    verdict = llm.judge_facts("текст", {"industry": "IT"})
    assert captured["model"] == ROLE_MODELS["judge"]
    assert verdict["supported"] is True


def test_judge_facts_model_param(monkeypatch):
    captured = {}
    monkeypatch.setattr(
        llm, "client",
        _fake_client(captured, '{"supported": false, "issues": ["нет факта"]}'))
    verdict = llm.judge_facts("текст", {"industry": "IT"}, model="test-judge")
    assert captured["model"] == "test-judge"
    assert verdict["supported"] is False


def test_generate_sequence_uses_writer_role(monkeypatch):
    captured = {}
    monkeypatch.setattr(outreach, "client", _fake_client(captured, _EMAILS_JSON))
    emails = outreach.generate_sequence({"company": "X", "website": "x.ru"})
    assert captured["model"] == ROLE_MODELS["writer"]
    assert not outreach._validate_emails(emails)


def test_generate_sequence_model_param(monkeypatch):
    captured = {}
    monkeypatch.setattr(outreach, "client", _fake_client(captured, _EMAILS_JSON))
    outreach.generate_sequence({"company": "X"}, model="test-writer")
    assert captured["model"] == "test-writer"


def test_make_client_uses_config_base_url():
    """Единый provider: base_url клиента — из config (.env), не зашит."""
    client = provider.make_client()
    # OpenAI нормализует base_url (добавляет завершающий слэш).
    assert str(client.base_url).rstrip("/") == config.BASE_URL.rstrip("/")