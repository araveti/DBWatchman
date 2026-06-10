"""NVIDIA OpenAI-compatible AI client for DB Watchman."""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any

from db_watchman.config_loader import NvidiaSettings, mask_secret

logger = logging.getLogger(__name__)


class NvidiaAIClient:
    """Thin wrapper around NVIDIA's OpenAI-compatible chat completions API."""

    def __init__(self, settings: NvidiaSettings) -> None:
        self.settings = settings
        if not settings.has_api_key:
            raise ValueError("NVIDIA API key is missing")

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError("openai package is required for NVIDIA AI calls") from exc

        self._client = OpenAI(
            base_url=settings.base_url,
            api_key=settings.api_key,
        )
        logger.info(
            "Initialized NVIDIA AI client | model=%s | base_url=%s | api_key=%s",
            settings.model,
            settings.base_url,
            mask_secret(settings.api_key),
        )

    def analyze(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        """Send curated context to NVIDIA and return structured audit analysis."""
        started_at = time.perf_counter()
        logger.info(
            "Starting NVIDIA AI analysis | model=%s | messages=%s | max_tokens=%s | "
            "reasoning_budget=%s",
            self.settings.model,
            len(messages),
            self.settings.max_tokens,
            self.settings.reasoning_budget,
        )

        completion = self._client.chat.completions.create(
            model=self.settings.model,
            messages=messages,
            temperature=self.settings.temperature,
            top_p=self.settings.top_p,
            max_tokens=self.settings.max_tokens,
            extra_body={
                "chat_template_kwargs": {
                    "enable_thinking": self.settings.enable_thinking,
                },
                "reasoning_budget": self.settings.reasoning_budget,
            },
            stream=True,
        )

        content_parts: list[str] = []
        reasoning_chars = 0

        for chunk in completion:
            if not chunk.choices:
                continue

            delta = chunk.choices[0].delta
            reasoning = getattr(delta, "reasoning_content", None)
            if reasoning:
                reasoning_chars += len(reasoning)

            if delta.content is not None:
                content_parts.append(delta.content)

        elapsed_seconds = round(time.perf_counter() - started_at, 3)
        raw_response = "".join(content_parts).strip()
        logger.info(
            "Completed NVIDIA AI analysis | model=%s | output_chars=%s | "
            "reasoning_chars=%s | elapsed_seconds=%s",
            self.settings.model,
            len(raw_response),
            reasoning_chars,
            elapsed_seconds,
        )
        return _parse_json_response(raw_response)


def build_local_fallback_analysis(
    profile: dict[str, Any],
    selected_columns: list[dict[str, Any]],
) -> dict[str, Any]:
    """Create deterministic structured analysis when external AI is unavailable."""
    column_analysis = []
    junk_flags = 0
    for column in selected_columns:
        null_percentage = float(column.get("null_percentage", 0.0))
        semantic_type = str(column.get("semantic_type", "Unknown"))
        risk = "Healthy"
        if null_percentage >= 40:
            risk = "Critical"
            junk_flags += 1
        elif null_percentage >= 15 or semantic_type in {"User Feedback", "Free Text", "Internal Log"}:
            risk = "Warning"

        column_analysis.append(
            {
                "column_name": column.get("name"),
                "semantic_purpose": semantic_type,
                "junk_assessment": (
                    f"Null rate is {null_percentage:.2f}%. "
                    "No AI call was made, so this is a local rule-based assessment."
                ),
                "word_map_insights": _local_word_map_summary(column),
                "risk_rating": risk,
                "cleanup_recommendation": _local_cleanup_recommendation(risk, semantic_type),
            }
        )

    total_columns = max(1, len(selected_columns))
    junk_percentage = round((junk_flags / total_columns) * 100, 2)
    health = "Healthy" if junk_percentage < 20 else "Warning" if junk_percentage < 60 else "Critical"

    return {
        "report_title": f"Rule-Based Sanitization Audit: {profile.get('file_name', 'dataset')}",
        "executive_summary": (
            "External AI was not used for this run. DB Watchman generated a "
            "deterministic local audit from profiled metadata and selected columns."
        ),
        "junk_data_percentage": junk_percentage,
        "health_rating": health,
        "column_analysis": column_analysis,
        "cleanup_recommendations": [
            "Configure NVIDIA credentials for high-fidelity reasoning.",
            "Review warning and critical columns before automating cleanup.",
        ],
    }


def _parse_json_response(raw_response: str) -> dict[str, Any]:
    cleaned = _strip_markdown_fences(raw_response)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        json_candidate = _extract_json_object(cleaned)
        if json_candidate:
            try:
                parsed = json.loads(json_candidate)
            except json.JSONDecodeError:
                parsed = None
        else:
            parsed = None

    if isinstance(parsed, dict):
        return parsed

    logger.warning("AI response was not valid JSON; using parse-error analysis shell")
    return {
        "report_title": "AI Sanitization Audit",
        "executive_summary": (
            "The AI response could not be parsed as valid JSON. Refine the prompt "
            "or reduce context size, then rerun the audit."
        ),
        "junk_data_percentage": 0.0,
        "health_rating": "Warning",
        "column_analysis": [],
        "cleanup_recommendations": [
            "Open the saved prompt preview and tighten the JSON output instruction.",
            "Rerun with fewer selected columns if the response exceeded token limits.",
        ],
    }


def _strip_markdown_fences(value: str) -> str:
    text = value.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _extract_json_object(value: str) -> str | None:
    start = value.find("{")
    end = value.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    return value[start : end + 1]


def _local_word_map_summary(column: dict[str, Any]) -> str:
    values = column.get("top_5_values", [])
    if not values:
        return "No frequent-value context was available for local word-map interpretation."
    formatted = ", ".join(f"{item.get('value')} ({item.get('count')})" for item in values[:5])
    return f"Most frequent profiled values: {formatted}."


def _local_cleanup_recommendation(risk: str, semantic_type: str) -> str:
    if risk == "Critical":
        return "Prioritize this column for DBA review before retention or purge actions."
    if risk == "Warning":
        return f"Review {semantic_type.lower()} patterns and confirm whether repeated values are valid business data."
    return "Keep monitoring; no immediate cleanup action suggested by local rules."
