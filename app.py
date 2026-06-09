"""DB Watchman Phase 1 local demo launcher."""

from __future__ import annotations

import argparse
import logging
import sys
import webbrowser
from pathlib import Path

from db_watchman import DataSanitizer
from db_watchman.logging_config import configure_logging
from db_watchman.report_builder import build_profile_report

SUPPORTED_EXTENSIONS = {".csv", ".xls", ".xlsx", ".xlsm"}
logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run DB Watchman Phase 1 profiler.")
    parser.add_argument("--file", type=Path, default=None, help="Optional dataset path")
    parser.add_argument("--chunk-size", type=int, default=100_000)
    parser.add_argument("--no-open", action="store_true", help="Do not open the HTML report")
    args = parser.parse_args()

    configure_logging()

    selected_file = args.file or _ask_for_dataset()
    if selected_file is None:
        logger.info("No file selected. Exiting DB Watchman launcher.")
        return 0

    if selected_file.suffix.lower() not in SUPPORTED_EXTENSIONS:
        _show_error("Only excel and csv are allowed.")
        logger.warning("Rejected unsupported file type | file=%s", selected_file)
        return 1

    try:
        sanitizer = DataSanitizer(chunk_size=args.chunk_size)
        profile = sanitizer.profile_dataset(selected_file)
        report_path = build_profile_report(profile)
    except Exception as exc:
        logger.exception("DB Watchman profile run failed | file=%s", selected_file)
        _show_error(f"Analysis failed: {exc}")
        return 1

    message = f"Analysis completed successfully.\n\nReport generated:\n{report_path.resolve()}"
    logger.info(message.replace("\n", " | "))
    _show_info(message)

    if not args.no_open:
        webbrowser.open(report_path.resolve().as_uri())

    print(report_path.resolve())
    return 0


def _ask_for_dataset() -> Path | None:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except Exception as exc:
        logger.exception("Could not load tkinter file picker")
        raise RuntimeError("File picker is unavailable in this Python environment") from exc

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    file_name = filedialog.askopenfilename(
        title="Select a CSV or Excel file for DB Watchman",
        filetypes=[
            ("CSV and Excel files", "*.csv *.xls *.xlsx *.xlsm"),
            ("CSV files", "*.csv"),
            ("Excel files", "*.xls *.xlsx *.xlsm"),
            ("All files", "*.*"),
        ],
    )
    root.destroy()

    return Path(file_name) if file_name else None


def _show_error(message: str) -> None:
    _show_messagebox("error", "DB Watchman", message)
    print(message, file=sys.stderr)


def _show_info(message: str) -> None:
    _show_messagebox("info", "DB Watchman", message)


def _show_messagebox(kind: str, title: str, message: str) -> None:
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        if kind == "error":
            messagebox.showerror(title, message, parent=root)
        else:
            messagebox.showinfo(title, message, parent=root)
        root.destroy()
    except Exception:
        logger.debug("Messagebox unavailable; continuing with terminal output")


if __name__ == "__main__":
    raise SystemExit(main())
