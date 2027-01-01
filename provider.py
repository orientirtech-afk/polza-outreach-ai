"""
Единый provider (Phase 2): одно место создания OpenAI-клиента.

Base URL + ключ — из config (.env). Основная — локальная :8080
(решение владельца 01.01, GLM убрана). Внешний провайдер — только по
решению владельца и через тот же config, без переписывания llm/outreach.
"""

from openai import OpenAI

from config import API_KEY, BASE_URL


def make_client() -> OpenAI:
    """OpenAI-клиент к провайдеру, настроенному в .env."""
    return OpenAI(api_key=API_KEY, base_url=BASE_URL)