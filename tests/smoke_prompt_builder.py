"""Smoke test for semantic enrichment and AI prompt construction."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from db_watchman.prompt_builder import build_ai_messages, estimate_tokens
from db_watchman.semantic_detector import enrich_profile_with_semantics


def main() -> None:
    profile = {
        "run_id": "test-run",
        "file_name": "customer_feedback.csv",
        "file_type": "structured",
        "total_rows": 2,
        "total_columns": 2,
        "chunk_count": 1,
        "columns": [
            {
                "name": "customer_comments",
                "technical_type": "object/text",
                "null_percentage": 0,
                "representative_samples": ["test value", "real business feedback"],
            },
            {
                "name": "created_at",
                "technical_type": "datetime",
                "null_percentage": 0,
                "representative_samples": ["2026-01-01", "2026-01-02"],
            },
        ],
    }

    enriched = enrich_profile_with_semantics(profile)
    assert enriched["columns"][0]["semantic_type"] == "User Feedback"
    assert enriched["columns"][1]["semantic_type"] == "System Timestamp"

    messages, preview = build_ai_messages(enriched, enriched["columns"][:1])
    assert len(messages) == 2
    assert "DB Watchman Chief Data Auditor" in messages[0]["content"]
    assert "customer_feedback.csv" in preview
    assert "Return raw JSON only" in preview
    assert "Do not include HTML" in preview
    assert estimate_tokens(preview) > 0

    print("Prompt builder smoke test passed")


if __name__ == "__main__":
    main()
