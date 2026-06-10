# DBWatchman

The Intelligent Database Sanitization Engine.

## Phase 1 Demo Flow

DB Watchman Phase 1 is a local Python proof of concept for profiling CSV and
Excel datasets before deeper junk-data analysis is added.

Current flow:

1. Run the launcher.
2. Select a CSV, Excel, PDF, or Word file from the file picker.
3. The ingestion engine profiles rows, columns, inferred data types, semantic types, and nulls.
4. For structured files, DB Watchman asks which columns should go to deep-dive analysis.
5. A prompt preview is printed and saved under `prompt_previews/`.
6. NVIDIA AI analysis runs when credentials are configured; otherwise a local fallback audit is generated.
7. The AI returns raw JSON analysis. DB Watchman renders the final HTML locally.
8. A self-contained HTML report is generated under `reports/`.
9. Unsupported file types are rejected with: `Only CSV, Excel, PDF, and Word documents are allowed.`

## Run Locally

Use the project virtual environment:

```powershell
.\.venv\Scripts\python.exe app.py
```

For repeatable test runs without opening the browser:

```powershell
.\.venv\Scripts\python.exe app.py --file defects_data.csv --chunk-size 1000 --non-interactive --no-ai --no-open
```

To preview the AI prompt without spending external API tokens, keep `--no-ai` and omit
`--no-prompt-preview`.

```powershell
.\.venv\Scripts\python.exe app.py --file defects_data.csv --chunk-size 1000 --non-interactive --no-ai --no-open
```

## NVIDIA AI Setup

Copy the example properties file:

```powershell
Copy-Item config\watchman.properties.example config\local.properties
```

Then fill:

```text
nvidia.api_key=<your local NVIDIA API key>
```

`config/local.properties` is ignored by Git. You can also set `NVIDIA_API_KEY`
as an environment variable instead.

The NVIDIA client uses the OpenAI-compatible endpoint:

```text
https://integrate.api.nvidia.com/v1
```

The default model is configurable:

```text
nvidia.model=nvidia/nemotron-3-ultra-550b-a55b
```

Token usage is controlled through local properties:

```text
nvidia.max_tokens=4096
nvidia.reasoning_budget=2048
```

Increase these only when the prompt preview shows that the file context needs a deeper answer.

## Project Structure

```text
app.py                     # Local demo launcher with file picker
db_watchman/
  ai_client.py              # NVIDIA OpenAI-compatible AI client
  config_loader.py          # Local property loading
  data_sanitizer.py         # CSV/Excel ingestion and profiling engine
  document_ingestor.py      # PDF/DOCX profiling
  logging_config.py         # Console and rotating file logger setup
  prompt_builder.py         # Prompt payload and preview generation
  report_builder.py         # HTML profile report generator
  sanitizer_logic.py        # Orchestration and human-in-the-loop selector
  semantic_detector.py      # Rule-based semantic type detection
examples/
  profile_excel.py          # CLI profiler helper
tests/
  smoke_profile_excel.py    # Streaming XLSX smoke test
```

## Dependencies

The copied `.venv` is kept local for PyCharm convenience and is ignored by Git.
Use `requirements.txt` only if the environment needs to be recreated later.
