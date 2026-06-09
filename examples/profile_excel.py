"""Run the DB Watchman ingestion profiler against a local tabular file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from db_watchman import DataSanitizer
from db_watchman.logging_config import configure_logging


def main() -> None:
    parser = argparse.ArgumentParser(description="Profile a CSV or Excel file.")
    parser.add_argument("file", type=Path, help="Path to .csv, .xls, .xlsx, or .xlsm file")
    parser.add_argument("--sheet", default=None, help="Optional sheet name")
    parser.add_argument("--header-row", type=int, default=1, help="1-based header row")
    parser.add_argument("--chunk-size", type=int, default=100_000)
    args = parser.parse_args()

    configure_logging()

    sanitizer = DataSanitizer(chunk_size=args.chunk_size)
    profile = sanitizer.profile_dataset(
        args.file,
        sheet_name=args.sheet,
        header_row=args.header_row,
    )
    print(json.dumps(profile, indent=2, default=str))


if __name__ == "__main__":
    main()
