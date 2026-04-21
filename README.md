# NL2SQL Analyst

A schema-aware natural language to SQL system. Ask questions in plain English, get executable SQL, live results, and automatic Plotly charts — with a **self-healing retry loop** that corrects failed queries without user intervention.

## What makes this production-grade

| Feature | Detail |
|---------|--------|
| **Schema introspection** | Reads live table/column/type info + sample values before generating SQL |
| **Self-correcting SQL** | If execution fails, feeds error + failed SQL back to LLM for correction (up to 3 retries) |
| **SQL safety layer** | Blocks all non-SELECT statements via regex + first-keyword check before execution |
| **Multi-database** | SQLite, PostgreSQL, MySQL — any SQLAlchemy-compatible connection string |
| **Auto-visualization** | Heuristic chart selector: bar, line, pie, scatter, histogram, metric, table |
| **Query history** | Every NL→SQL pair stored with execution time, correction count, preview rows |

## Architecture

```
POST /api/query/
      │
      ▼
Schema introspection (live DB)
      │
      ▼
LLM SQL generation (GPT-4o / Claude 3.5)
  [schema + dialect hints injected into system prompt]
      │
      ▼
SQL safety check (blocks non-SELECT)
      │
      ▼
Execute on target DB
      │
    ┌─┴─────────────────┐
    │ success           │ error
    ▼                   ▼
Auto-chart        LLM correction loop
suggestion         (up to 3 retries)
    │                   │
    └─────────┬─────────┘
              ▼
        Save to history (SQLite)
```

## Stack

| Component | Technology |
|-----------|-----------|
| API | FastAPI + Uvicorn |
| LLM | GPT-4o or Claude 3.5 Sonnet |
| Schema introspection | SQLAlchemy `inspect()` |
| Multi-DB | SQLite / PostgreSQL / MySQL |
| Charts | Plotly Express |
| Dashboard | Streamlit |
| History DB | SQLite (app metadata) |

## Quick start

### 1. Seed the sample database

```bash
pip install -r requirements.txt
python sample_data/seed.py
# Creates sample_data/ecommerce.db with customers/products/orders/order_items
```

### 2. Configure

```bash
cp .env.example .env
# Add OPENAI_API_KEY=sk-...
```

### 3. Run

```bash
# API
uvicorn app.main:app --reload

# Dashboard (separate terminal)
streamlit run dashboard.py
```

Or with Docker:
```bash
docker compose up --build
```

- API: `http://localhost:8000`
- Dashboard: `http://localhost:8501`
- API docs: `http://localhost:8000/docs`

### 4. Connect a database

In the dashboard sidebar, connect with:
```
sqlite:///sample_data/ecommerce.db
```

Or via API:
```bash
curl -X POST http://localhost:8000/api/datasources/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "ecommerce",
    "connection_string": "sqlite:///sample_data/ecommerce.db"
  }'
```

### 5. Ask questions

```bash
curl -X POST http://localhost:8000/api/query/ \
  -H "Content-Type: application/json" \
  -d '{
    "question": "Top 10 customers by total spend",
    "datasource_id": "<id from step 4>"
  }'
```

## Sample questions (ecommerce DB)

- "Top 10 customers by total spend"
- "Monthly revenue in 2023 as a time series"
- "Which product categories have the highest average order value?"
- "How many orders were placed per region?"
- "List products that have never been ordered"
- "What percentage of orders were cancelled?"

## API reference

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/datasources/` | GET / POST | List or register datasources |
| `/api/datasources/{id}` | GET / DELETE | Get or remove datasource |
| `/api/datasources/{id}/schema` | GET | Inspect live schema |
| `/api/query/` | POST | Run NL→SQL query |
| `/api/query/history` | GET | Query history (`?datasource_id=`) |
| `/health` | GET | Health check |

## Testing

```bash
pytest -v
```

Tests cover SQL safety validation, schema introspection, and chart suggestion — no LLM calls required.
