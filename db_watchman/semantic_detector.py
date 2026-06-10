"""Rule-based semantic type detection for DB Watchman profiles."""

from __future__ import annotations

from typing import Any


SEMANTIC_RULES = [
    ("System Timestamp", ("created", "updated", "modified", "timestamp", "date", "time")),
    ("Identifier", ("id", "uuid", "guid", "key", "number", "no")),
    ("User Feedback", ("comment", "feedback", "review", "remarks", "description", "note")),
    ("Internal Log", ("log", "trace", "stack", "error", "debug", "message")),
    ("Financial Amount", ("amount", "cost", "price", "fee", "revenue", "charge")),
    ("Status/Category", ("status", "severity", "category", "type", "priority", "state")),
    ("Location", ("address", "city", "state", "country", "zip", "postal", "location")),
    ("Operational Metadata", ("source", "system", "owner", "team", "batch", "job")),
]


def detect_semantic_type(column: dict[str, Any]) -> str:
    """Infer a column's business meaning using name and technical profile."""
    name = str(column.get("name", "")).lower()
    technical_type = str(
        column.get("technical_type") or column.get("inferred_type") or ""
    ).lower()

    for semantic_type, keywords in SEMANTIC_RULES:
        if any(keyword in name for keyword in keywords):
            return semantic_type

    if technical_type == "datetime":
        return "System Timestamp"
    if technical_type == "numeric":
        return "Metric/Measurement"
    if technical_type == "boolean":
        return "Flag"
    if technical_type == "object/text":
        return "Free Text"
    return "Unknown"


def enrich_profile_with_semantics(profile: dict[str, Any]) -> dict[str, Any]:
    enriched_columns = []
    for column in profile.get("columns", []):
        enriched = dict(column)
        enriched["semantic_type"] = detect_semantic_type(enriched)
        enriched_columns.append(enriched)

    enriched_profile = dict(profile)
    enriched_profile["columns"] = enriched_columns
    return enriched_profile
