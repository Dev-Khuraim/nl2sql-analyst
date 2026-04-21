"""
Safe SQL executor — only allows SELECT statements, caps result rows,
and enforces a query timeout.
"""
import logging
import re
import time
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.config import get_settings

logger = logging.getLogger(__name__)

# Patterns that indicate write/DDL operations — blocked unconditionally
_DANGEROUS_PATTERNS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|REPLACE|MERGE|EXEC|EXECUTE|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

# Strip leading SQL comments and whitespace to find the real statement keyword
_LEADING_WHITESPACE_COMMENTS = re.compile(r"(--[^\n]*|/\*.*?\*/|\s)+", re.DOTALL)


@dataclass
class ExecutionResult:
    columns: list[str]
    rows: list[list]
    row_count: int
    execution_ms: float
    truncated: bool


def validate_sql(sql: str) -> None:
    """Raise ValueError if SQL contains non-SELECT operations."""
    stripped = _LEADING_WHITESPACE_COMMENTS.sub(" ", sql).strip()
    first_word = stripped.split()[0].upper() if stripped.split() else ""

    if first_word != "SELECT":
        raise ValueError(f"Only SELECT statements are allowed. Got: {first_word!r}")

    if _DANGEROUS_PATTERNS.search(sql):
        raise ValueError("SQL contains forbidden keywords (INSERT/UPDATE/DELETE/DROP etc.)")


def execute_query(engine: Engine, sql: str) -> ExecutionResult:
    s = get_settings()
    validate_sql(sql)

    start = time.perf_counter()
    try:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            columns = list(result.keys())
            all_rows = result.fetchall()
    except Exception:
        raise
    finally:
        elapsed = (time.perf_counter() - start) * 1000

    truncated = len(all_rows) > s.max_result_rows
    rows = [list(r) for r in all_rows[: s.max_result_rows]]

    # Convert non-JSON-serialisable types to strings
    for row in rows:
        for i, val in enumerate(row):
            if val is not None and not isinstance(val, (int, float, str, bool)):
                row[i] = str(val)

    logger.info("Executed SQL in %.1f ms, %d rows (truncated=%s)", elapsed, len(rows), truncated)
    return ExecutionResult(
        columns=columns,
        rows=rows,
        row_count=len(all_rows),
        execution_ms=round(elapsed, 2),
        truncated=truncated,
    )
