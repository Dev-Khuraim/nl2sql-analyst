import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.datasources.inspector import introspect_schema
from app.datasources.registry import evict_engine, get_engine, test_connection
from app.db import crud
from app.db.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/datasources", tags=["datasources"])


class DataSourceCreate(BaseModel):
    name: str
    description: str = ""
    connection_string: str


@router.post("/", status_code=201)
def register_datasource(body: DataSourceCreate, db: Session = Depends(get_db)):
    if crud.get_datasource_by_name(db, body.name):
        raise HTTPException(status_code=409, detail=f"Datasource '{body.name}' already exists")

    ok, err = test_connection(body.connection_string)
    if not ok:
        raise HTTPException(status_code=422, detail=f"Cannot connect to database: {err}")

    # Detect dialect from connection string
    cs = body.connection_string.lower()
    if "postgresql" in cs or "postgres" in cs:
        dialect = "postgresql"
    elif "mysql" in cs:
        dialect = "mysql"
    else:
        dialect = "sqlite"

    ds = crud.create_datasource(db, body.name, body.description, dialect, body.connection_string)

    # Count tables
    try:
        engine = get_engine(ds.id, body.connection_string)
        schema = introspect_schema(engine, sample_rows=0)
        crud.update_datasource_table_count(db, ds.id, len(schema.tables))
    except Exception as exc:
        logger.warning("Could not count tables for %s: %s", ds.id, exc)

    return _serialize(ds)


@router.get("/")
def list_datasources(db: Session = Depends(get_db)):
    return [_serialize(ds) for ds in crud.list_datasources(db)]


@router.get("/{ds_id}")
def get_datasource(ds_id: str, db: Session = Depends(get_db)):
    ds = crud.get_datasource(db, ds_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Datasource not found")
    return _serialize(ds)


@router.get("/{ds_id}/schema")
def get_schema(ds_id: str, db: Session = Depends(get_db)):
    ds = _get_or_404(db, ds_id)
    engine = get_engine(ds.id, ds.connection_string)
    schema = introspect_schema(engine)
    return {
        "dialect": schema.dialect,
        "tables": [
            {
                "name": t.name,
                "row_estimate": t.row_estimate,
                "columns": [
                    {"name": c.name, "type": c.type, "primary_key": c.primary_key, "nullable": c.nullable}
                    for c in t.columns
                ],
            }
            for t in schema.tables
        ],
    }


@router.delete("/{ds_id}", status_code=204)
def delete_datasource(ds_id: str, db: Session = Depends(get_db)):
    if not crud.delete_datasource(db, ds_id):
        raise HTTPException(status_code=404, detail="Datasource not found")
    evict_engine(ds_id)


def _get_or_404(db, ds_id):
    ds = crud.get_datasource(db, ds_id)
    if not ds:
        raise HTTPException(status_code=404, detail="Datasource not found")
    return ds


def _serialize(ds) -> dict:
    return {
        "id": ds.id,
        "name": ds.name,
        "description": ds.description,
        "dialect": ds.dialect,
        "table_count": ds.table_count,
        "created_at": ds.created_at.isoformat(),
    }
