"""Prompt construction for DB Watchman AI audits."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


SYSTEM_PROMPT = (
    "You are the DB Watchman Chief Data Auditor. Your task is to provide a "
    "high-fidelity sanitization report. You must move beyond generalities and "
    "provide specific, column-level insights. Return only valid JSON that "
    "matches the requested schema."
)


def build_ai_messages(
    profile: dict[str, Any],
    selected_columns: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, str]], str]:
    """Build token-conscious messages and a readable prompt preview."""
    file_type = str(profile.get("file_type", "structured"))
    payload = _build_context_payload(profile, selected_columns)
    payload_json = json.dumps(payload, indent=2, default=str)

    if file_type in {"pdf", "docx"}:
        analysis_structure = _document_analysis_structure()
    else:
        analysis_structure = _structured_analysis_structure()

    user_prompt = f"""Analyze the following dataset metadata and sample data for the file: {profile.get("file_name", "unknown")}.

Input Context:
{payload_json}

Requested Analysis Structure:
{analysis_structure}

Output Format:
Return raw JSON only. Do not wrap the answer in Markdown fences. Do not include HTML.
Use this schema:
{_json_output_schema(file_type)}"""

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    preview = f"SYSTEM:\n{SYSTEM_PROMPT}\n\nUSER:\n{user_prompt}\n"
    return messages, preview


def save_prompt_preview(
    prompt_text: str,
    run_id: str,
    output_dir: str | Path = "prompt_previews",
) -> Path:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    output_path = Path(output_dir) / f"prompt_{run_id[:8]}.txt"
    output_path.write_text(prompt_text, encoding="utf-8")
    return output_path


def estimate_tokens(text: str) -> int:
    # Rough planning estimate only. This prevents accidental over-sharing when
    # the exact model tokenizer is unavailable in the local POC environment.
    return max(1, len(text) // 4)


def _build_context_payload(
    profile: dict[str, Any],
    selected_columns: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    if profile.get("file_type") in {"pdf", "docx"}:
        return {
            "file_name": profile.get("file_name"),
            "file_type": profile.get("file_type"),
            "metadata": profile.get("metadata", {}),
            "structural_markers": profile.get("structural_markers", {}),
            "page_count": profile.get("page_count"),
            "paragraph_count": profile.get("paragraph_count"),
            "table_count": profile.get("table_count"),
            "pages": profile.get("pages", [])[:8],
            "sample_text": profile.get("sample_text", ""),
        }

    columns = selected_columns if selected_columns is not None else profile.get("columns", [])
    return {
        "file_name": profile.get("file_name"),
        "file_type": profile.get("file_type", "structured"),
        "total_rows": profile.get("total_rows"),
        "total_columns": profile.get("total_columns"),
        "chunk_count": profile.get("chunk_count"),
        "columns_selected_for_deep_dive": columns,
    }


def _structured_analysis_structure() -> str:
    return """Structured Files:
For every selected column, provide:
- Description: What is the semantic purpose of this data?
- Junk Assessment: Identify placeholder text, test values, nulls, repeated symbols,
  meaningless IDs, data quality drift, or retention policy concerns.
- Word Map Insights: Analyze frequent words and distinguish useless information
  from business value.
- Column Risk Rating: Critical, Warning, or Healthy.

Final Scoring:
- Junk Data Percentage.
- Health Rating: Critical, Warning, or Healthy.
- Recommended cleanup actions.

Do not design the report visually. DB Watchman will render the HTML locally."""


def _document_analysis_structure() -> str:
    return """Unstructured Files:
- Summarize the document intent.
- Identify headers, footers, metadata, repeated boilerplate, or redundant sections.
- Identify purge candidates.
- Identify sections with business value.

Final Scoring:
- Junk Data Percentage.
- Health Rating: Critical, Warning, or Healthy.
- Recommended cleanup actions.

Do not design the report visually. DB Watchman will render the HTML locally."""


def _json_output_schema(file_type: str) -> str:
    common = {
        "report_title": "Short domain-aware audit title",
        "executive_summary": "Concise summary of the file's hygiene posture",
        "junk_data_percentage": 0.0,
        "health_rating": "Critical | Warning | Healthy",
        "cleanup_recommendations": [
            "Specific recommended cleanup action"
        ],
    }

    if file_type in {"pdf", "docx"}:
        common["document_analysis"] = {
            "document_intent": "Concise document purpose",
            "boilerplate_sections": [
                "Repeated or redundant section"
            ],
            "purge_candidates": [
                "Content that can likely be removed"
            ],
            "business_value_sections": [
                "Content worth retaining"
            ],
        }
    else:
        common["column_analysis"] = [
            {
                "column_name": "Column name exactly as provided",
                "semantic_purpose": "Business meaning of the column",
                "junk_assessment": "Specific junk or quality issues found",
                "word_map_insights": "Frequent-value or frequent-word interpretation",
                "risk_rating": "Critical | Warning | Healthy",
                "cleanup_recommendation": "Column-specific cleanup action",
            }
        ]

    return json.dumps(common, indent=2)
