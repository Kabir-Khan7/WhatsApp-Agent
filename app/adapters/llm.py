import json
import logging
from datetime import date
from typing import Any
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from app.config import get_settings
from app.mis.endpoints import get_enabled_endpoints

logger = logging.getLogger("app.adapters.llm")


class ExtractedParam(BaseModel):
    key: str
    value: str


class ExtractedQuery(BaseModel):
    intent: str = Field(
        description="Exact endpoint name from the catalog, or 'unknown' if unsupported/unclear."
    )
    params: list[ExtractedParam] = Field(
        default_factory=list,
        description="Extracted parameter key/value pairs explicitly stated in the user message.",
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score between 0.0 and 1.0.",
    )
    reason: str = Field(
        default="",
        description="Brief 1-sentence reason for the intent choice or why it is unknown.",
    )

    def params_dict(self) -> dict[str, Any]:
        return {p.key: p.value for p in self.params if p.value.strip()}


def _build_catalog_prompt() -> str:
    endpoints = get_enabled_endpoints()
    lines: list[str] = []
    for ep in endpoints.values():
        p_desc = ", ".join(
            f"{p.name} ({p.param_type}, {'required' if p.required else 'optional'}): {p.description}"
            for p in ep.params
        )
        lines.append(f"- {ep.name}: {ep.description}\n  Params: {p_desc or 'none'}")
    return "\n".join(lines)


class GeminiIntentExtractor:
    """Maps English MIS Support messages to strict read-only endpoint intents."""

    def extract(self, user_text: str) -> ExtractedQuery:
        settings = get_settings()
        if not settings.gemini_api_key or "change-me" in settings.gemini_api_key:
            return ExtractedQuery(
                intent="unknown",
                confidence=0.0,
                reason="gemini_api_key_not_configured",
            )

        catalog = _build_catalog_prompt()
        today_str = date.today().isoformat()
        system_instruction = (
            f"You are an intent and parameter extractor for an MIS Support bot (today is {today_str}).\n"
            "Rules:\n"
            "1. Output ONLY an intent name from the catalog below, or 'unknown'.\n"
            "2. NEVER invent or guess missing parameter values. Only include params explicitly stated by the user.\n"
            "3. Understand relative dates (today, yesterday, this_week, last_week, last_month).\n"
            "4. IMPORTANT: If the user asks for a report/endpoint in the catalog (e.g. 'sales report') "
            "EVEN IF required parameters like period or reference_id are missing, STILL return that exact "
            "endpoint name with params=[] — our system will ask the user with a numbered list of options.\n"
            "5. ONLY return intent='unknown' when the message is greeting-only, off-topic, or clearly "
            "does not match ANY endpoint in the catalog.\n\n"
            f"Available read-only MIS endpoints:\n{catalog}"
        )

        client = genai.Client(api_key=settings.gemini_api_key)
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=user_text,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.0,
                    response_mime_type="application/json",
                    response_schema=ExtractedQuery,
                ),
            )
            data = json.loads(response.text)
            return ExtractedQuery.model_validate(data)
        except Exception as exc:
            logger.exception("Gemini extraction failed")
            return ExtractedQuery(
                intent="unknown",
                confidence=0.0,
                reason=f"llm_error:{type(exc).__name__}",
            )
