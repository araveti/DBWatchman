# DBWatchman

The Intelligent Database Sanitization Engine.

## Phase 1 Demo Flow

DB Watchman Phase 1 is a local Python proof of concept for profiling CSV and
Excel datasets before deeper junk-data analysis is added.

Current flow:

1. Run the launcher.
2. Select a CSV or Excel file from the file picker.
3. The ingestion engine profiles rows, columns, inferred data types, and nulls.
4. A self-contained HTML report is generated under `reports/`.
5. Unsupported file types are rejected with: `Only excel and csv are allowed.`

## Run Locally

Use the project virtual environment:

```powershell
.\.venv\Scripts\python.exe app.py
```

For repeatable test runs without opening the browser:

```powershell
.\.venv\Scripts\python.exe app.py --file defects_data.csv --chunk-size 1000 --no-open
```

## Project Structure

```text
app.py                     # Local demo launcher with file picker
db_watchman/
  data_sanitizer.py         # CSV/Excel ingestion and profiling engine
  logging_config.py         # Console and rotating file logger setup
  report_builder.py         # HTML profile report generator
examples/
  profile_excel.py          # CLI profiler helper
tests/
  smoke_profile_excel.py    # Streaming XLSX smoke test
```

## Dependencies

The copied `.venv` is kept local for PyCharm convenience and is ignored by Git.
Use `requirements.txt` only if the environment needs to be recreated later.
