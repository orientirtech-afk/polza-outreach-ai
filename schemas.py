"""
Pydantic-схемы Phase 1.

Единственная форма ответа LLM-анализа (`llm.analyze_company`). Раньше
валидация была ручной в `llm.normalize_result`; теперь:
- форма объявлена один раз здесь,
- `llm.normalize_result` делает лёгкую приведения типов, затем валидирует
  через `CompanyAnalysis`,
- невалидный ответ -> `empty_result()` (статус `bad_json`/`llm_empty`
  решает `analyze_company`, а не схема).

`SCHEMA_VERSION` в `config.py` — версия этой формы; при правке полей
поднимать версию, иначе LLM-кэш отдаст старую форму.
"""

from pydantic import BaseModel, Field


class CompanyAnalysis(BaseModel):
    company_summary: str | None = None
    industry: str | None = None
    products: list[str] = Field(default_factory=list)
    markets: list[str] = Field(default_factory=list)
    decision_maker_name: str | None = None
    decision_maker_position: str | None = None
    personalization: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
