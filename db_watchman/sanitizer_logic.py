"""High-level DB Watchman audit orchestration."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from db_watchman.ai_client import NvidiaAIClient, build_local_fallback_analysis
from db_watchman.config_loader import load_nvidia_settings
from db_watchman.data_sanitizer import DataSanitizer
from db_watchman.document_ingestor import profile_document
from db_watchman.prompt_builder import build_ai_messages, estimate_tokens, save_prompt_preview
from db_watchman.report_builder import build_audit_report
from db_watchman.semantic_detector import enrich_profile_with_semantics

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".csv", ".xls", ".xlsx", ".xlsm", ".pdf", ".docx"}
STRUCTURED_EXTENSIONS = {".csv", ".xls", ".xlsx", ".xlsm"}
DOCUMENT_EXTENSIONS = {".pdf", ".docx"}


@dataclass(slots=True)
class AuditRunResult:
    profile: dict[str, Any]
    selected_columns: list[dict[str, Any]]
    prompt_preview: str
    prompt_preview_path: Path | None
    report_path: Path
    ai_used: bool


class SanitizerOrchestrator:
    """Coordinate profiling, human review, AI analysis, and reporting."""

    def __init__(
        self,
        chunk_size: int = 10_000,
        use_ai: bool = True,
        interactive: bool = True,
        show_prompt: bool = True,
        max_ai_columns: int = 6,
    ) -> None:
        self.chunk_size = chunk_size
        self.use_ai = use_ai
        self.interactive = interactive
        self.show_prompt = show_prompt
        self.max_ai_columns = max_ai_columns

    def run(self, file_path: str | Path) -> AuditRunResult:
        path = Path(file_path)
        self._validate_path(path)

        if path.suffix.lower() in STRUCTURED_EXTENSIONS:
            profile = self._profile_structured(path)
            selected_columns = self._select_structured_columns(profile)
        else:
            profile = self._profile_document(path)
            selected_columns = []

        messages, prompt_preview = build_ai_messages(profile, selected_columns)
        prompt_preview_path = save_prompt_preview(
            prompt_preview,
            str(profile.get("run_id", "unknown")),
        )

        logger.info(
            "Prepared AI prompt preview | run_id=%s | estimated_tokens=%s | preview=%s",
            profile.get("run_id"),
            estimate_tokens(prompt_preview),
            prompt_preview_path,
        )

        if self.show_prompt:
            _print_prompt_preview(prompt_preview)

        audit_analysis, ai_used = self._run_ai_or_fallback(profile, selected_columns, messages)
        report_path = build_audit_report(profile, audit_analysis, ai_used=ai_used)

        return AuditRunResult(
            profile=profile,
            selected_columns=selected_columns,
            prompt_preview=prompt_preview,
            prompt_preview_path=prompt_preview_path,
            report_path=report_path,
            ai_used=ai_used,
        )

    def _profile_structured(self, path: Path) -> dict[str, Any]:
        sanitizer = DataSanitizer(chunk_size=self.chunk_size)
        profile = sanitizer.profile_dataset(path)
        profile["file_type"] = "structured"
        return enrich_profile_with_semantics(profile)

    def _profile_document(self, path: Path) -> dict[str, Any]:
        sanitizer = DataSanitizer(chunk_size=self.chunk_size)
        return profile_document(path, run_id=sanitizer.run_id)

    def _select_structured_columns(self, profile: dict[str, Any]) -> list[dict[str, Any]]:
        columns = list(profile.get("columns", []))
        recommended = _recommended_columns(columns, self.max_ai_columns)

        if not self.interactive:
            logger.info(
                "Using automatic AI column selection | run_id=%s | columns=%s",
                profile.get("run_id"),
                [column.get("name") for column in recommended],
            )
            return recommended

        print("\nDB Watchman column selector")
        print("Choose columns for deep-dive AI analysis. Press Enter for recommended columns.\n")
        for index, column in enumerate(columns, start=1):
            marker = "*" if column in recommended else " "
            print(
                f"{marker} [{index}] {column.get('name')} | "
                f"{column.get('technical_type') or column.get('inferred_type')} | "
                f"{column.get('semantic_type')} | null {column.get('null_percentage')}%"
            )

        raw_choice = input("\nEnter column numbers, comma separated: ").strip()
        if not raw_choice:
            selected = recommended
        else:
            selected = []
            for token in raw_choice.split(","):
                token = token.strip()
                if not token:
                    continue
                try:
                    selected.append(columns[int(token) - 1])
                except (ValueError, IndexError):
                    logger.warning("Ignoring invalid column selector token | token=%s", token)

        if not selected:
            selected = recommended

        logger.info(
            "Selected columns for AI analysis | run_id=%s | columns=%s",
            profile.get("run_id"),
            [column.get("name") for column in selected],
        )
        return selected[: self.max_ai_columns]

    def _run_ai_or_fallback(
        self,
        profile: dict[str, Any],
        selected_columns: list[dict[str, Any]],
        messages: list[dict[str, str]],
    ) -> tuple[dict[str, Any], bool]:
        settings = load_nvidia_settings()

        if not self.use_ai:
            logger.info("AI disabled by command flag; using local fallback")
            return build_local_fallback_analysis(profile, selected_columns), False

        if not settings.has_api_key:
            logger.warning("NVIDIA API key is missing; using local fallback")
            return build_local_fallback_analysis(profile, selected_columns), False

        client = NvidiaAIClient(settings)
        return client.analyze(messages), True

    @staticmethod
    def _validate_path(path: Path) -> None:
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise ValueError("Only CSV, Excel, PDF, and Word documents are allowed.")


def _recommended_columns(columns: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    priority_semantics = {"User Feedback", "Free Text", "Internal Log", "Location"}
    scored = []
    for column in columns:
        score = 0
        if column.get("semantic_type") in priority_semantics:
            score += 3
        if (column.get("technical_type") or column.get("inferred_type")) == "object/text":
            score += 2
        if float(column.get("null_percentage", 0.0)) > 10:
            score += 1
        scored.append((score, column))

    recommended = [column for score, column in sorted(scored, key=lambda item: item[0], reverse=True) if score > 0]
    if not recommended:
        recommended = columns[:limit]
    return recommended[:limit]


def _print_prompt_preview(prompt_preview: str) -> None:
    print("\n" + "=" * 88)
    print("DB WATCHMAN AI PROMPT PREVIEW")
    print("=" * 88)
    print(prompt_preview)
    print("=" * 88 + "\n")
