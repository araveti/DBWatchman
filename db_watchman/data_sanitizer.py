"""Core ingestion and profiling engine for DB Watchman."""

from __future__ import annotations

import logging
import time
import uuid
import warnings
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class _ColumnProfile:
    """Internal accumulator used to profile a column across streamed chunks."""

    name: str
    total_values: int = 0
    non_null_count: int = 0
    null_count: int = 0
    inferred_type_votes: Counter[str] = field(default_factory=Counter)

    def update(self, series: pd.Series) -> None:
        self.total_values += int(len(series))
        null_count = int(series.isna().sum())
        self.null_count += null_count
        self.non_null_count += int(len(series) - null_count)
        self.inferred_type_votes[_infer_series_type(series)] += 1

    def to_dict(self) -> dict[str, Any]:
        if not self.inferred_type_votes:
            inferred_type = "empty"
        else:
            inferred_type = self.inferred_type_votes.most_common(1)[0][0]

        null_percentage = (
            round((self.null_count / self.total_values) * 100, 2)
            if self.total_values
            else 0.0
        )

        return {
            "name": self.name,
            "inferred_type": inferred_type,
            "total_values": self.total_values,
            "non_null_count": self.non_null_count,
            "null_count": self.null_count,
            "null_percentage": null_percentage,
        }


class DataSanitizer:
    """Read large tabular files and generate initial table/column profiles."""

    def __init__(self, chunk_size: int = 100_000, run_id: str | None = None) -> None:
        if chunk_size <= 0:
            raise ValueError("chunk_size must be greater than zero")

        self.chunk_size = chunk_size
        self.run_id = run_id or str(uuid.uuid4())
        logger.info(
            "Initialized DataSanitizer | run_id=%s | chunk_size=%s",
            self.run_id,
            self.chunk_size,
        )

    def read_large_excel(
        self,
        file_path: str | Path,
        sheet_name: str | int | None = None,
        header_row: int = 1,
    ) -> Iterator[pd.DataFrame]:
        """Yield an Excel file as pandas DataFrame chunks.

        For .xlsx/.xlsm files, openpyxl read-only mode streams rows from disk so
        we do not need to load the full workbook into memory. Older .xls files
        cannot be streamed by openpyxl, so they fall back to pandas in one chunk.
        """
        path = Path(file_path)
        self._validate_excel_path(path)

        logger.info(
            "Starting Excel read | run_id=%s | file=%s | sheet=%s",
            self.run_id,
            path.name,
            sheet_name,
        )

        if path.suffix.lower() in {".xlsx", ".xlsm"}:
            yield from self._stream_openpyxl_chunks(path, sheet_name, header_row)
            return

        logger.warning(
            "Falling back to non-streaming pandas read for legacy Excel file | "
            "run_id=%s | file=%s",
            self.run_id,
            path.name,
        )
        dataframe = pd.read_excel(path, sheet_name=sheet_name or 0, header=header_row - 1)
        yield dataframe

    def read_large_csv(
        self,
        file_path: str | Path,
        **read_csv_kwargs: Any,
    ) -> Iterator[pd.DataFrame]:
        """Yield a CSV file as pandas DataFrame chunks."""
        path = Path(file_path)
        self._validate_csv_path(path)

        logger.info(
            "Starting CSV read | run_id=%s | file=%s",
            self.run_id,
            path.name,
        )

        yield from pd.read_csv(path, chunksize=self.chunk_size, **read_csv_kwargs)

    def read_large_dataset(
        self,
        file_path: str | Path,
        sheet_name: str | int | None = None,
        header_row: int = 1,
        **read_csv_kwargs: Any,
    ) -> Iterator[pd.DataFrame]:
        """Yield supported tabular files as pandas DataFrame chunks."""
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix in {".xls", ".xlsx", ".xlsm"}:
            yield from self.read_large_excel(
                path,
                sheet_name=sheet_name,
                header_row=header_row,
            )
            return

        if suffix == ".csv":
            yield from self.read_large_csv(path, **read_csv_kwargs)
            return

        raise ValueError("Only .csv, .xls, .xlsx, and .xlsm files are supported")

    def profile_excel(
        self,
        file_path: str | Path,
        sheet_name: str | int | None = None,
        header_row: int = 1,
    ) -> dict[str, Any]:
        """Return a structured Excel profile containing table and column metadata."""
        return self.profile_dataset(
            file_path,
            sheet_name=sheet_name,
            header_row=header_row,
        )

    def profile_dataset(
        self,
        file_path: str | Path,
        sheet_name: str | int | None = None,
        header_row: int = 1,
        **read_csv_kwargs: Any,
    ) -> dict[str, Any]:
        """Return a structured profile containing table and column metadata."""
        started_at = time.perf_counter()
        path = Path(file_path)
        column_profiles: dict[str, _ColumnProfile] = {}
        total_rows = 0
        chunk_count = 0

        logger.info(
            "Starting data profile | run_id=%s | file=%s",
            self.run_id,
            path.name,
        )

        for chunk in self.read_large_dataset(
            path,
            sheet_name=sheet_name,
            header_row=header_row,
            **read_csv_kwargs,
        ):
            chunk_count += 1
            total_rows += len(chunk)
            logger.debug(
                "Profiling chunk | run_id=%s | chunk=%s | rows=%s | columns=%s",
                self.run_id,
                chunk_count,
                len(chunk),
                len(chunk.columns),
            )

            for column in chunk.columns:
                column_name = str(column)
                if column_name not in column_profiles:
                    column_profiles[column_name] = _ColumnProfile(name=column_name)
                column_profiles[column_name].update(chunk[column])

        elapsed_seconds = round(time.perf_counter() - started_at, 3)
        profile = {
            "run_id": self.run_id,
            "file_name": path.name,
            "sheet_name": sheet_name if sheet_name is not None else "active/default",
            "chunk_size": self.chunk_size,
            "chunk_count": chunk_count,
            "total_rows": total_rows,
            "total_columns": len(column_profiles),
            "columns": [profile.to_dict() for profile in column_profiles.values()],
            "elapsed_seconds": elapsed_seconds,
        }

        logger.info(
            "Completed data profile | run_id=%s | rows=%s | columns=%s | chunks=%s | "
            "elapsed_seconds=%s",
            self.run_id,
            total_rows,
            len(column_profiles),
            chunk_count,
            elapsed_seconds,
        )
        return profile

    def _stream_openpyxl_chunks(
        self,
        path: Path,
        sheet_name: str | int | None,
        header_row: int,
    ) -> Iterator[pd.DataFrame]:
        workbook = load_workbook(path, read_only=True, data_only=True)
        worksheet = self._select_worksheet(workbook, sheet_name)

        headers: list[str] | None = None
        buffer: list[tuple[Any, ...]] = []
        chunk_index = 0

        try:
            for row_index, row in enumerate(worksheet.iter_rows(values_only=True), start=1):
                if row_index < header_row:
                    continue

                if row_index == header_row:
                    headers = _normalize_headers(row)
                    logger.info(
                        "Detected Excel headers | run_id=%s | columns=%s",
                        self.run_id,
                        len(headers),
                    )
                    continue

                buffer.append(row)

                if len(buffer) >= self.chunk_size:
                    chunk_index += 1
                    yield self._build_dataframe_chunk(buffer, headers, chunk_index)
                    buffer = []

            if buffer:
                chunk_index += 1
                yield self._build_dataframe_chunk(buffer, headers, chunk_index)
        finally:
            workbook.close()

    def _build_dataframe_chunk(
        self,
        rows: list[tuple[Any, ...]],
        headers: list[str] | None,
        chunk_index: int,
    ) -> pd.DataFrame:
        if headers is None:
            raise ValueError("Could not detect a header row in the Excel file")

        # Each streamed row is aligned to the header width so ragged Excel rows
        # do not shift values into the wrong business column during profiling.
        normalized_rows = [
            tuple(row[: len(headers)]) + (None,) * max(0, len(headers) - len(row))
            for row in rows
        ]
        dataframe = pd.DataFrame(normalized_rows, columns=headers)

        logger.debug(
            "Yielding DataFrame chunk | run_id=%s | chunk=%s | rows=%s",
            self.run_id,
            chunk_index,
            len(dataframe),
        )
        return dataframe

    @staticmethod
    def _select_worksheet(workbook: Any, sheet_name: str | int | None) -> Any:
        if sheet_name is None:
            return workbook.active

        if isinstance(sheet_name, int):
            return workbook.worksheets[sheet_name]

        return workbook[sheet_name]

    @staticmethod
    def _validate_excel_path(path: Path) -> None:
        if not path.exists():
            raise FileNotFoundError(f"Excel file not found: {path}")

        if path.suffix.lower() not in {".xls", ".xlsx", ".xlsm"}:
            raise ValueError("Only .xls, .xlsx, and .xlsm Excel files are supported")

    @staticmethod
    def _validate_csv_path(path: Path) -> None:
        if not path.exists():
            raise FileNotFoundError(f"CSV file not found: {path}")

        if path.suffix.lower() != ".csv":
            raise ValueError("Only .csv files are supported by read_large_csv")


def _normalize_headers(raw_headers: tuple[Any, ...]) -> list[str]:
    headers: list[str] = []
    seen: Counter[str] = Counter()

    for index, value in enumerate(raw_headers, start=1):
        header = str(value).strip() if value is not None else f"Unnamed_{index}"
        header = header or f"Unnamed_{index}"
        seen[header] += 1

        if seen[header] > 1:
            header = f"{header}_{seen[header]}"

        headers.append(header)

    return headers


def _infer_series_type(series: pd.Series) -> str:
    non_null = series.dropna()
    if non_null.empty:
        return "empty"

    if pd.api.types.is_bool_dtype(non_null):
        return "boolean"

    if pd.api.types.is_datetime64_any_dtype(non_null):
        return "datetime"

    if pd.api.types.is_numeric_dtype(non_null):
        return "numeric"

    # Object columns often contain date strings in Excel exports. We sample
    # before parsing so profiling remains lightweight on very large files.
    sample = non_null.astype(str).head(200)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        parsed_dates = pd.to_datetime(sample, errors="coerce")
        if len(sample) and parsed_dates.notna().mean() >= 0.8:
            return "datetime"

    return "object/text"
