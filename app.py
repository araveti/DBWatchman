"""DB Watchman Phase 1 local demo launcher."""

from __future__ import annotations

import argparse
import logging
import sys
import webbrowser
from pathlib import Path

from db_watchman.logging_config import configure_logging
from db_watchman.sanitizer_logic import SUPPORTED_EXTENSIONS, SanitizerOrchestrator

logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run DB Watchman Phase 1 profiler.")
    parser.add_argument("--file", type=Path, default=None, help="Optional dataset path")
    parser.add_argument("--chunk-size", type=int, default=10_000)
    parser.add_argument("--no-ai", action="store_true", help="Skip NVIDIA AI and use local fallback")
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Automatically choose recommended columns for AI analysis",
    )
    parser.add_argument(
        "--no-prompt-preview",
        action="store_true",
        help="Do not print the AI prompt preview to the console",
    )
    parser.add_argument("--no-open", action="store_true", help="Do not open the HTML report")
    args = parser.parse_args()

    configure_logging()

    selected_file = args.file or _ask_for_dataset()
    if selected_file is None:
        logger.info("No file selected. Exiting DB Watchman launcher.")
        return 0

    if selected_file.suffix.lower() not in SUPPORTED_EXTENSIONS:
        _show_error("Only CSV, Excel, PDF, and Word documents are allowed.")
        logger.warning("Rejected unsupported file type | file=%s", selected_file)
        return 1

    try:
        orchestrator = SanitizerOrchestrator(
            chunk_size=args.chunk_size,
            use_ai=not args.no_ai,
            interactive=not args.non_interactive,
            show_prompt=not args.no_prompt_preview,
        )
        result = orchestrator.run(selected_file)
        report_path = result.report_path
    except Exception as exc:
        logger.exception("DB Watchman profile run failed | file=%s", selected_file)
        _show_error(f"Analysis failed: {exc}")
        return 1

    message = (
        "Analysis completed successfully.\n\n"
        f"Report generated:\n{report_path.resolve()}"
    )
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
        title="Select a CSV, Excel, PDF, or Word file for DB Watchman",
        filetypes=[
            ("Supported files", "*.csv *.xls *.xlsx *.xlsm *.pdf *.docx"),
            ("CSV files", "*.csv"),
            ("Excel files", "*.xls *.xlsx *.xlsm"),
            ("PDF files", "*.pdf"),
            ("Word files", "*.docx"),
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
