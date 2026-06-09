"""HTML report generation for DB Watchman profile runs."""

from __future__ import annotations

import html
import logging
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


TYPE_COLORS = {
    "numeric": "#0f8b8d",
    "datetime": "#d95d39",
    "object/text": "#4f6d7a",
    "boolean": "#7a5c99",
    "empty": "#9a9a9a",
}


def build_profile_report(
    profile: dict[str, Any],
    output_dir: str | Path = "reports",
) -> Path:
    """Create a self-contained HTML profile report and return its file path."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    run_id = str(profile.get("run_id", "unknown"))
    file_name = str(profile.get("file_name", "dataset"))
    safe_stem = _safe_file_stem(file_name)
    output_path = Path(output_dir) / f"db_watchman_profile_{safe_stem}_{run_id[:8]}.html"

    html_content = _render_html(profile)
    output_path.write_text(html_content, encoding="utf-8")

    logger.info(
        "Generated HTML profile report | run_id=%s | report=%s",
        run_id,
        output_path,
    )
    return output_path


def _render_html(profile: dict[str, Any]) -> str:
    columns = list(profile.get("columns", []))
    type_counts = Counter(str(column.get("inferred_type", "unknown")) for column in columns)
    total_rows = int(profile.get("total_rows", 0))
    total_columns = int(profile.get("total_columns", 0))
    chunk_count = int(profile.get("chunk_count", 0))
    null_total = sum(int(column.get("null_count", 0)) for column in columns)
    value_total = sum(int(column.get("total_values", 0)) for column in columns)
    completeness = round(100 - ((null_total / value_total) * 100), 2) if value_total else 0.0
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>DB Watchman Profile Report</title>
  <style>
    :root {{
      --ink: #17212b;
      --muted: #65727f;
      --line: #dce3e8;
      --panel: #ffffff;
      --bg: #f4f7f8;
      --accent: #0f8b8d;
      --accent-2: #d95d39;
      --accent-3: #4f6d7a;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: "Segoe UI", Arial, sans-serif;
      color: var(--ink);
      background: var(--bg);
    }}
    .hero {{
      color: white;
      background:
        linear-gradient(120deg, rgba(15, 139, 141, 0.92), rgba(31, 53, 73, 0.94)),
        repeating-linear-gradient(90deg, rgba(255,255,255,0.08) 0 1px, transparent 1px 58px);
      padding: 34px 40px 28px;
    }}
    .hero h1 {{
      margin: 0 0 8px;
      font-size: 34px;
      font-weight: 750;
      letter-spacing: 0;
    }}
    .hero p {{
      margin: 4px 0;
      color: rgba(255,255,255,0.88);
      font-size: 15px;
    }}
    main {{
      max-width: 1180px;
      margin: 0 auto;
      padding: 26px 24px 40px;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }}
    .kpi, .panel {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: 0 10px 28px rgba(23, 33, 43, 0.06);
    }}
    .kpi {{
      padding: 18px;
      min-height: 112px;
    }}
    .kpi span {{
      color: var(--muted);
      display: block;
      font-size: 13px;
      margin-bottom: 8px;
    }}
    .kpi strong {{
      display: block;
      font-size: 29px;
      line-height: 1.1;
    }}
    .grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
      margin-bottom: 18px;
    }}
    .panel {{
      padding: 20px;
    }}
    .panel h2 {{
      margin: 0 0 14px;
      font-size: 18px;
      letter-spacing: 0;
    }}
    .type-row, .column-row {{
      display: grid;
      grid-template-columns: 128px 1fr 72px;
      gap: 12px;
      align-items: center;
      margin: 12px 0;
      font-size: 14px;
    }}
    .bar-track {{
      width: 100%;
      height: 13px;
      border-radius: 999px;
      background: #e9eef2;
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      border-radius: 999px;
      background: var(--accent);
    }}
    .matrix {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(26px, 1fr));
      gap: 7px;
      margin-top: 18px;
    }}
    .cell {{
      aspect-ratio: 1;
      border-radius: 5px;
      background: #cfd9df;
      border: 1px solid rgba(23, 33, 43, 0.08);
    }}
    .cell.on {{ background: var(--accent); }}
    table {{
      width: 100%;
      border-collapse: collapse;
      overflow: hidden;
      border-radius: 8px;
      background: white;
    }}
    th, td {{
      border-bottom: 1px solid var(--line);
      padding: 12px 10px;
      text-align: left;
      font-size: 14px;
    }}
    th {{
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      background: #f8fafb;
    }}
    .badge {{
      display: inline-block;
      border-radius: 999px;
      color: white;
      font-size: 12px;
      padding: 5px 9px;
      min-width: 78px;
      text-align: center;
    }}
    .footer {{
      color: var(--muted);
      font-size: 12px;
      margin-top: 18px;
    }}
    @media (max-width: 850px) {{
      .kpi-grid, .grid {{
        grid-template-columns: 1fr;
      }}
      .hero {{
        padding: 26px 22px;
      }}
      main {{
        padding: 18px 14px 32px;
      }}
    }}
  </style>
</head>
<body>
  <section class="hero">
    <h1>DB Watchman Profile Report</h1>
    <p>File: {_escape(profile.get("file_name", "dataset"))}</p>
    <p>Run ID: {_escape(profile.get("run_id", "unknown"))} | Generated: {generated_at}</p>
  </section>
  <main>
    <section class="kpi-grid">
      {_kpi("Rows scanned", f"{total_rows:,}")}
      {_kpi("Columns mapped", f"{total_columns:,}")}
      {_kpi("Chunks processed", f"{chunk_count:,}")}
      {_kpi("Completeness", f"{completeness:.2f}%")}
    </section>

    <section class="grid">
      <div class="panel">
        <h2>Column Type Distribution</h2>
        {_render_type_distribution(type_counts, total_columns)}
      </div>
      <div class="panel">
        <h2>Dataset Footprint</h2>
        <p style="color: var(--muted); margin: 0;">Each square represents a visual slice of the scanned row volume.</p>
        {_render_footprint(total_rows)}
      </div>
    </section>

    <section class="panel">
      <h2>Column Health Map</h2>
      {_render_column_table(columns)}
    </section>

    <p class="footer">DB Watchman Phase 1 local profile report. No external API calls were used for this report.</p>
  </main>
</body>
</html>
"""


def _render_type_distribution(type_counts: Counter[str], total_columns: int) -> str:
    if not type_counts:
        return "<p>No columns were detected.</p>"

    rows = []
    for type_name, count in sorted(type_counts.items()):
        width = round((count / total_columns) * 100, 2) if total_columns else 0
        color = TYPE_COLORS.get(type_name, "#65727f")
        rows.append(
            f"""<div class="type-row">
  <span>{_escape(type_name)}</span>
  <div class="bar-track"><div class="bar-fill" style="width: {width}%; background: {color};"></div></div>
  <strong>{count}</strong>
</div>"""
        )
    return "\n".join(rows)


def _render_footprint(total_rows: int) -> str:
    active_cells = 0 if total_rows <= 0 else min(60, max(1, round(total_rows / max(total_rows, 1) * 60)))
    cells = [
        f'<div class="cell{" on" if index < active_cells else ""}"></div>'
        for index in range(60)
    ]
    return f'<div class="matrix">{"".join(cells)}</div>'


def _render_column_table(columns: list[dict[str, Any]]) -> str:
    if not columns:
        return "<p>No column metadata available.</p>"

    table_rows = []
    for column in columns:
        type_name = str(column.get("inferred_type", "unknown"))
        color = TYPE_COLORS.get(type_name, "#65727f")
        null_percentage = float(column.get("null_percentage", 0.0))
        completeness = max(0.0, min(100.0, 100.0 - null_percentage))

        # Completeness is shown as the main bar because the first DBA question
        # during profiling is whether a column has enough data to trust later.
        table_rows.append(
            f"""<tr>
  <td>{_escape(column.get("name", ""))}</td>
  <td><span class="badge" style="background: {color};">{_escape(type_name)}</span></td>
  <td>{int(column.get("non_null_count", 0)):,}</td>
  <td>{int(column.get("null_count", 0)):,}</td>
  <td>
    <div class="column-row" style="grid-template-columns: 1fr 64px; margin: 0;">
      <div class="bar-track"><div class="bar-fill" style="width: {completeness:.2f}%;"></div></div>
      <strong>{completeness:.2f}%</strong>
    </div>
  </td>
</tr>"""
        )

    return f"""<table>
  <thead>
    <tr>
      <th>Column</th>
      <th>Inferred Type</th>
      <th>Non-null</th>
      <th>Null</th>
      <th>Completeness</th>
    </tr>
  </thead>
  <tbody>
    {"".join(table_rows)}
  </tbody>
</table>"""


def _kpi(label: str, value: str) -> str:
    return f"""<div class="kpi">
  <span>{_escape(label)}</span>
  <strong>{_escape(value)}</strong>
</div>"""


def _escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _safe_file_stem(file_name: str) -> str:
    stem = Path(file_name).stem.lower()
    cleaned = "".join(character if character.isalnum() else "_" for character in stem)
    return cleaned.strip("_") or "dataset"
