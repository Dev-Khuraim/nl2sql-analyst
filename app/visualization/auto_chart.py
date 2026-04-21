"""
Auto-chart suggestion based on result shape.

Heuristics:
  - 1 column, 1 row  → single metric (KPI)
  - 1 column, N rows → histogram / list
  - 2 columns: text + number → bar chart
  - 2 columns: date/time + number → line chart
  - 2+ columns, many rows → table (default)
  - Exactly 2 numeric columns → scatter
  - Aggregated (≤20 rows, first col is label) → pie if ≤8 categories else bar
"""
import re
from typing import Any

_DATE_PATTERNS = re.compile(r"\d{4}-\d{2}-\d{2}|^\d{4}$", re.IGNORECASE)
_TIME_WORDS = re.compile(r"\b(date|time|year|month|week|day|hour|period|quarter)\b", re.IGNORECASE)


def _is_numeric(value: Any) -> bool:
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, str):
        try:
            float(value.replace(",", ""))
            return True
        except ValueError:
            return False
    return False


def _looks_like_date(col_name: str, sample_values: list) -> bool:
    if _TIME_WORDS.search(col_name):
        return True
    for v in sample_values:
        if v and _DATE_PATTERNS.search(str(v)):
            return True
    return False


def suggest_chart(columns: list[str], rows: list[list]) -> str:
    if not columns or not rows:
        return "table"

    n_cols = len(columns)
    n_rows = len(rows)

    if n_cols == 1 and n_rows == 1:
        return "metric"

    if n_cols == 1:
        return "histogram"

    # Check column types using first few rows as samples
    sample = rows[:20]
    col_is_numeric = []
    for ci in range(n_cols):
        vals = [row[ci] for row in sample if len(row) > ci and row[ci] is not None]
        col_is_numeric.append(bool(vals) and all(_is_numeric(v) for v in vals))

    if n_cols == 2:
        c0_num, c1_num = col_is_numeric[0], col_is_numeric[1]

        if not c0_num and c1_num:
            # label + number
            first_col_vals = [row[0] for row in sample if row]
            if _looks_like_date(columns[0], first_col_vals):
                return "line"
            if n_rows <= 8:
                return "pie"
            return "bar"

        if c0_num and c1_num:
            return "scatter"

    if n_cols >= 2 and not col_is_numeric[0] and any(col_is_numeric[1:]):
        if n_rows <= 20:
            return "bar"

    return "table"
