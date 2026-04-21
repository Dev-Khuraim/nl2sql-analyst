"""
End-to-end NL→SQL pipeline:
  1. Introspect schema
  2. Generate SQL
  3. Execute — if fails, self-correct up to max_correction_attempts
  4. Suggest chart type
  5. Persist history
"""
import logging
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.config import get_settings
from app.datasources.executor import ExecutionResult, execute_query
from app.datasources.inspector import format_schema_for_prompt, introspect_schema
from app.datasources.registry import get_engine
from app.db import crud
from app.db.models import DataSource
from app.nl2sql.generator import GenerationResult, correct_sql, generate_sql
from app.visualization.auto_chart import suggest_chart

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    query_id: str
    question: str
    sql: str
    columns: list[str]
    rows: list[list]
    row_count: int
    execution_ms: float
    correction_attempts: int
    chart_type: str
    truncated: bool


def run_query(db: Session, datasource: DataSource, question: str) -> PipelineResult:
    s = get_settings()
    history = crud.create_query(db, datasource_id=datasource.id, question=question)

    engine = get_engine(datasource.id, datasource.connection_string)

    # ── Schema introspection ──────────────────────────────────────────────────
    schema = introspect_schema(engine)
    schema_text = format_schema_for_prompt(schema)

    # ── SQL generation ────────────────────────────────────────────────────────
    gen: GenerationResult = generate_sql(question, schema_text, dialect=schema.dialect)
    sql = gen.sql
    correction_attempts = 0
    exec_result: ExecutionResult | None = None

    # ── Execution with self-correction loop ───────────────────────────────────
    last_error = ""
    for attempt in range(s.max_correction_attempts + 1):
        try:
            exec_result = execute_query(engine, sql)
            break
        except Exception as exc:
            last_error = str(exc)
            logger.warning("SQL attempt %d failed: %s", attempt + 1, last_error)
            if attempt < s.max_correction_attempts:
                sql = correct_sql(sql, last_error, schema_text)
                correction_attempts += 1
            else:
                crud.fail_query(db, history.id, error=last_error, generated_sql=gen.sql)
                raise RuntimeError(f"Query failed after {s.max_correction_attempts} correction attempts: {last_error}")

    assert exec_result is not None

    # ── Chart suggestion ──────────────────────────────────────────────────────
    chart_type = suggest_chart(exec_result.columns, exec_result.rows)

    # ── Persist ───────────────────────────────────────────────────────────────
    preview = [dict(zip(exec_result.columns, row)) for row in exec_result.rows[:5]]
    crud.complete_query(
        db,
        history.id,
        generated_sql=gen.sql,
        final_sql=sql,
        correction_attempts=correction_attempts,
        row_count=exec_result.row_count,
        execution_ms=exec_result.execution_ms,
        result_preview=preview,
        chart_type=chart_type,
    )

    return PipelineResult(
        query_id=history.id,
        question=question,
        sql=sql,
        columns=exec_result.columns,
        rows=exec_result.rows,
        row_count=exec_result.row_count,
        execution_ms=exec_result.execution_ms,
        correction_attempts=correction_attempts,
        chart_type=chart_type,
        truncated=exec_result.truncated,
    )
