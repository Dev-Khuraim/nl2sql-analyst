import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import crud
from app.db.database import get_db
from app.nl2sql.pipeline import run_query

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/query", tags=["query"])


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=5)
    datasource_id: str


@router.post("/")
def ask(body: QueryRequest, db: Session = Depends(get_db)):
    ds = crud.get_datasource(db, body.datasource_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Datasource not found")

    try:
        result = run_query(db, ds, body.question)
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "query_id": result.query_id,
        "question": result.question,
        "sql": result.sql,
        "columns": result.columns,
        "rows": result.rows,
        "row_count": result.row_count,
        "execution_ms": result.execution_ms,
        "correction_attempts": result.correction_attempts,
        "chart_type": result.chart_type,
        "truncated": result.truncated,
    }


@router.get("/history")
def get_history(
    datasource_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, le=200),
    db: Session = Depends(get_db),
):
    records = crud.list_history(db, datasource_id=datasource_id, limit=limit)
    return [
        {
            "id": r.id,
            "question": r.question,
            "final_sql": r.final_sql,
            "status": r.status,
            "row_count": r.row_count,
            "execution_ms": r.execution_ms,
            "correction_attempts": r.correction_attempts,
            "chart_type": r.chart_type,
            "error": r.error,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in records
    ]
