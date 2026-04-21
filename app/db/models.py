import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, Integer, String, Text
from sqlalchemy.dialects.sqlite import JSON as SQLITE_JSON
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class DataSource(Base):
    """A registered database connection."""
    __tablename__ = "datasources"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), unique=True, nullable=False)
    description = Column(Text, default="")
    dialect = Column(String(50), nullable=False)   # sqlite | postgresql | mysql
    connection_string = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    table_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class QueryHistory(Base):
    """Record of every NL→SQL query run."""
    __tablename__ = "query_history"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    datasource_id = Column(String(36), nullable=False)
    question = Column(Text, nullable=False)
    generated_sql = Column(Text)
    final_sql = Column(Text)           # may differ if self-correction kicked in
    correction_attempts = Column(Integer, default=0)
    status = Column(String(20), default="pending")  # pending | success | failed
    row_count = Column(Integer)
    execution_ms = Column(Float)
    error = Column(Text)
    result_preview = Column(JSON)      # first 5 rows as JSON
    chart_type = Column(String(50))    # suggested chart type
    created_at = Column(DateTime, default=datetime.utcnow)
