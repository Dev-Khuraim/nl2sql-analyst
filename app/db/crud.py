from typing import Optional

from sqlalchemy.orm import Session

from app.db.models import DataSource, QueryHistory


# ── DataSources ───────────────────────────────────────────────────────────────

def create_datasource(db: Session, name: str, description: str, dialect: str, connection_string: str) -> DataSource:
    ds = DataSource(name=name, description=description, dialect=dialect, connection_string=connection_string)
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return ds


def get_datasource(db: Session, ds_id: str) -> Optional[DataSource]:
    return db.query(DataSource).filter(DataSource.id == ds_id).first()


def get_datasource_by_name(db: Session, name: str) -> Optional[DataSource]:
    return db.query(DataSource).filter(DataSource.name == name).first()


def list_datasources(db: Session) -> list[DataSource]:
    return db.query(DataSource).filter(DataSource.is_active.is_(True)).order_by(DataSource.created_at).all()


def update_datasource_table_count(db: Session, ds_id: str, count: int) -> None:
    db.query(DataSource).filter(DataSource.id == ds_id).update({"table_count": count})
    db.commit()


def delete_datasource(db: Session, ds_id: str) -> bool:
    ds = get_datasource(db, ds_id)
    if not ds:
        return False
    db.delete(ds)
    db.commit()
    return True


# ── Query History ─────────────────────────────────────────────────────────────

def create_query(db: Session, datasource_id: str, question: str) -> QueryHistory:
    q = QueryHistory(datasource_id=datasource_id, question=question)
    db.add(q)
    db.commit()
    db.refresh(q)
    return q


def complete_query(db: Session, query_id: str, **fields) -> None:
    fields["status"] = "success"
    db.query(QueryHistory).filter(QueryHistory.id == query_id).update(fields)
    db.commit()


def fail_query(db: Session, query_id: str, error: str, generated_sql: Optional[str] = None) -> None:
    update = {"status": "failed", "error": error}
    if generated_sql:
        update["generated_sql"] = generated_sql
    db.query(QueryHistory).filter(QueryHistory.id == query_id).update(update)
    db.commit()


def list_history(db: Session, datasource_id: Optional[str] = None, limit: int = 50) -> list[QueryHistory]:
    q = db.query(QueryHistory)
    if datasource_id:
        q = q.filter(QueryHistory.datasource_id == datasource_id)
    return q.order_by(QueryHistory.created_at.desc()).limit(limit).all()
