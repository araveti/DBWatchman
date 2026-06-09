"""Smoke test for streaming .xlsx ingestion and profiling."""

from __future__ import annotations

import tempfile
from pathlib import Path
import sys

from openpyxl import Workbook

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from db_watchman import DataSanitizer


def main() -> None:
    with tempfile.TemporaryDirectory() as temp_dir:
        workbook_path = Path(temp_dir) / "sample.xlsx"
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["id", "created_at", "comments"])
        sheet.append([1, "2026-01-01", "valid onboarding note"])
        sheet.append([2, "2026-01-02", "test"])
        sheet.append([3, "2026-01-03", None])
        sheet.append([4, "2026-01-04", "placeholder"])
        sheet.append([5, "2026-01-05", "customer requested access"])
        workbook.save(workbook_path)

        sanitizer = DataSanitizer(chunk_size=2)
        profile = sanitizer.profile_excel(workbook_path)

    assert profile["total_rows"] == 5
    assert profile["total_columns"] == 3
    assert profile["chunk_count"] == 3
    assert [column["name"] for column in profile["columns"]] == [
        "id",
        "created_at",
        "comments",
    ]

    print("Smoke test passed")


if __name__ == "__main__":
    main()
