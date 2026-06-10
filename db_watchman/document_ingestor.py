"""Document ingestion for PDF and Word files."""

from __future__ import annotations

import logging
from collections import Counter
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def profile_document(file_path: str | Path, run_id: str) -> dict[str, Any]:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        return _profile_pdf(path, run_id)
    if suffix == ".docx":
        return _profile_docx(path, run_id)

    raise ValueError("Only .pdf and .docx documents are supported")


def _profile_pdf(path: Path, run_id: str) -> dict[str, Any]:
    try:
        from PyPDF2 import PdfReader
    except ImportError as exc:
        raise RuntimeError("PyPDF2 is required for PDF ingestion") from exc

    logger.info("Starting PDF profile | run_id=%s | file=%s", run_id, path.name)
    reader = PdfReader(str(path))
    metadata = {str(key): str(value) for key, value in (reader.metadata or {}).items()}
    pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        pages.append(
            {
                "page_number": page_number,
                "line_count": len(lines),
                "char_count": len(text),
                "headers": lines[:2],
                "footers": lines[-2:] if len(lines) >= 2 else lines,
                "sample_text": _clip_text(" ".join(lines[:8])),
            }
        )

    all_lines = [
        marker
        for page in pages
        for marker in [*page["headers"], *page["footers"]]
        if marker
    ]
    repeated_markers = [
        {"text": text, "count": count}
        for text, count in Counter(all_lines).most_common(10)
        if count > 1
    ]

    profile = {
        "run_id": run_id,
        "file_name": path.name,
        "file_type": "pdf",
        "page_count": len(reader.pages),
        "metadata": metadata,
        "structural_markers": {
            "repeated_headers_or_footers": repeated_markers,
        },
        "pages": pages,
    }
    logger.info(
        "Completed PDF profile | run_id=%s | pages=%s",
        run_id,
        profile["page_count"],
    )
    return profile


def _profile_docx(path: Path, run_id: str) -> dict[str, Any]:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("python-docx is required for Word ingestion") from exc

    logger.info("Starting DOCX profile | run_id=%s | file=%s", run_id, path.name)
    document = Document(str(path))
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]
    headings = [
        paragraph.text.strip()
        for paragraph in document.paragraphs
        if paragraph.text.strip() and paragraph.style.name.lower().startswith("heading")
    ]

    properties = document.core_properties
    metadata = {
        "author": properties.author,
        "category": properties.category,
        "comments": properties.comments,
        "created": str(properties.created) if properties.created else "",
        "last_modified_by": properties.last_modified_by,
        "modified": str(properties.modified) if properties.modified else "",
        "subject": properties.subject,
        "title": properties.title,
    }

    marker_counts = Counter(paragraphs)
    repeated_markers = [
        {"text": text, "count": count}
        for text, count in marker_counts.most_common(10)
        if count > 1
    ]

    profile = {
        "run_id": run_id,
        "file_name": path.name,
        "file_type": "docx",
        "paragraph_count": len(paragraphs),
        "table_count": len(document.tables),
        "metadata": metadata,
        "structural_markers": {
            "headings": headings[:20],
            "repeated_paragraphs": repeated_markers,
        },
        "sample_text": _clip_text(" ".join(paragraphs[:12])),
    }
    logger.info(
        "Completed DOCX profile | run_id=%s | paragraphs=%s | tables=%s",
        run_id,
        profile["paragraph_count"],
        profile["table_count"],
    )
    return profile


def _clip_text(value: str, limit: int = 1600) -> str:
    if len(value) <= limit:
        return value
    return f"{value[:limit]}..."
