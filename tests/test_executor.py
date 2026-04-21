"""Tests for SQL safety validator and executor — uses in-memory SQLite."""
import pytest
from sqlalchemy import create_engine, text

from app.datasources.executor import ExecutionResult, execute_query, validate_sql


@pytest.fixture
def sqlite_engine():
    engine = create_engine("sqlite:///:memory:")
    with engine.connect() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, age INTEGER)"))
        conn.execute(text("INSERT INTO users VALUES (1, 'Alice', 30)"))
        conn.execute(text("INSERT INTO users VALUES (2, 'Bob', 25)"))
        conn.commit()
    return engine


def test_validate_sql_allows_select():
    validate_sql("SELECT * FROM users")  # should not raise


def test_validate_sql_blocks_insert():
    with pytest.raises(ValueError, match="Only SELECT"):
        validate_sql("INSERT INTO users VALUES (3, 'Eve', 22)")


def test_validate_sql_blocks_drop():
    with pytest.raises(ValueError, match="forbidden"):
        validate_sql("SELECT * FROM users; DROP TABLE users")


def test_validate_sql_blocks_update():
    with pytest.raises(ValueError, match="Only SELECT"):
        validate_sql("UPDATE users SET age = 99 WHERE id = 1")


def test_validate_sql_blocks_delete():
    with pytest.raises(ValueError, match="Only SELECT"):
        validate_sql("DELETE FROM users")


def test_execute_returns_rows(sqlite_engine):
    result = execute_query(sqlite_engine, "SELECT * FROM users ORDER BY id")
    assert result.row_count == 2
    assert result.columns == ["id", "name", "age"]
    assert result.rows[0] == [1, "Alice", 30]


def test_execute_raises_on_bad_sql(sqlite_engine):
    with pytest.raises(Exception):
        execute_query(sqlite_engine, "SELECT * FROM nonexistent_table")


def test_execute_rejects_insert(sqlite_engine):
    with pytest.raises(ValueError):
        execute_query(sqlite_engine, "INSERT INTO users VALUES (3, 'Eve', 22)")
