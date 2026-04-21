"""
Connection registry — creates and caches SQLAlchemy engines for user-registered
datasources. Supports SQLite, PostgreSQL, and MySQL.
"""
import logging
from typing import Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

_engines: dict[str, Engine] = {}


def _dialect_from_url(connection_string: str) -> str:
    cs = connection_string.lower()
    if cs.startswith("sqlite"):
        return "sqlite"
    if "postgresql" in cs or "postgres" in cs:
        return "postgresql"
    if "mysql" in cs:
        return "mysql"
    return "unknown"


def get_engine(datasource_id: str, connection_string: str) -> Engine:
    if datasource_id not in _engines:
        dialect = _dialect_from_url(connection_string)
        kwargs: dict = {"pool_pre_ping": True}
        if dialect == "sqlite":
            kwargs["connect_args"] = {"check_same_thread": False}
        _engines[datasource_id] = create_engine(connection_string, **kwargs)
        logger.info("Created engine for datasource %s (%s)", datasource_id, dialect)
    return _engines[datasource_id]


def evict_engine(datasource_id: str) -> None:
    engine = _engines.pop(datasource_id, None)
    if engine:
        engine.dispose()


def test_connection(connection_string: str) -> tuple[bool, Optional[str]]:
    """Verify a connection string is reachable. Returns (ok, error_message)."""
    try:
        engine = create_engine(connection_string, connect_args={"check_same_thread": False}
                               if connection_string.startswith("sqlite") else {})
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True, None
    except Exception as exc:
        return False, str(exc)
