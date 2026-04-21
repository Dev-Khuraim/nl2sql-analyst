"""Tests for auto chart suggestion heuristics."""
import pytest

from app.visualization.auto_chart import suggest_chart


def test_single_metric():
    assert suggest_chart(["total_revenue"], [[42000.0]]) == "metric"


def test_bar_label_plus_number():
    rows = [["Electronics", 1200], ["Clothing", 800], ["Books", 300]]
    assert suggest_chart(["category", "sales"], rows) == "bar"


def test_pie_small_categories():
    rows = [[f"Cat {i}", i * 100] for i in range(1, 6)]
    assert suggest_chart(["category", "revenue"], rows) == "pie"


def test_line_date_column():
    rows = [["2023-01-01", 5000], ["2023-02-01", 7000], ["2023-03-01", 6500]]
    assert suggest_chart(["order_date", "revenue"], rows) == "line"


def test_line_year_column():
    rows = [[2020, 100], [2021, 150], [2022, 180]]
    assert suggest_chart(["year", "count"], rows) == "line"


def test_scatter_two_numeric_cols():
    rows = [[1.5, 3.2], [2.1, 4.8], [3.0, 6.1]]
    assert suggest_chart(["price", "quantity"], rows) == "scatter"


def test_histogram_single_col():
    rows = [[x] for x in range(50)]
    assert suggest_chart(["value"], rows) == "histogram"


def test_table_fallback():
    rows = [["Alice", "NY", 30, "2023-01-01", "active"] for _ in range(100)]
    assert suggest_chart(["name", "city", "age", "date", "status"], rows) == "table"


def test_empty_returns_table():
    assert suggest_chart([], []) == "table"
    assert suggest_chart(["col"], []) == "table"
