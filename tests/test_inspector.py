"""Tests for schema introspection against in-memory SQLite."""
import pytest
from sqlalchemy import create_engine, text

from app.datasources.inspector import format_schema_for_prompt, introspect_schema


@pytest.fixture
def engine():
    e = create_engine("sqlite:///:memory:")
    with e.connect() as conn:
        conn.execute(text("""
            CREATE TABLE products (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                price REAL,
                category TEXT
            )
        """))
        conn.execute(text("INSERT INTO products VALUES (1, 'Widget', 9.99, 'Tools')"))
        conn.execute(text("INSERT INTO products VALUES (2, 'Gadget', 29.99, 'Electronics')"))
        conn.commit()
    return e


def test_introspect_finds_table(engine):
    schema = introspect_schema(engine, sample_rows=0)
    assert "products" in schema.table_names


def test_introspect_columns(engine):
    schema = introspect_schema(engine, sample_rows=0)
    table = next(t for t in schema.tables if t.name == "products")
    col_names = [c.name for c in table.columns]
    assert "id" in col_names
    assert "name" in col_names
    assert "price" in col_names


def test_introspect_primary_key(engine):
    schema = introspect_schema(engine, sample_rows=0)
    table = next(t for t in schema.tables if t.name == "products")
    pk_cols = [c.name for c in table.columns if c.primary_key]
    assert "id" in pk_cols


def test_introspect_row_count(engine):
    schema = introspect_schema(engine, sample_rows=0)
    table = next(t for t in schema.tables if t.name == "products")
    assert table.row_estimate == 2


def test_introspect_sample_values(engine):
    schema = introspect_schema(engine, sample_rows=3)
    table = next(t for t in schema.tables if t.name == "products")
    assert "category" in table.sample_values
    assert len(table.sample_values["category"]) > 0


def test_format_schema_contains_table(engine):
    schema = introspect_schema(engine, sample_rows=0)
    text = format_schema_for_prompt(schema)
    assert "products" in text
    assert "price" in text
    assert "sqlite" in text.lower()
