import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.db.models import Base

_engine = None


def _get_engine():
    global _engine
    if _engine is None:
        s = get_settings()
        # Ensure data directory exists for SQLite
        if s.app_database_url.startswith("sqlite"):
            db_path = s.app_database_url.replace("sqlite:///", "")
            os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        _engine = create_engine(s.app_database_url, connect_args={"check_same_thread": False})
    return _engine


def init_db() -> None:
    Base.metadata.create_all(_get_engine())


def get_db():
    engine = _get_engine()
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session() -> Session:
    engine = _get_engine()
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
