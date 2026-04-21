"""Streamlit NL2SQL analyst dashboard."""
import os

import httpx
import pandas as pd
import plotly.express as px
import streamlit as st

API = os.getenv("API_BASE_URL", "http://localhost:8000/api")

st.set_page_config(page_title="NL2SQL Analyst", page_icon="🧠", layout="wide")
st.title("🧠 NL2SQL Analyst")
st.caption("Ask questions in plain English — get SQL + charts instantly")

# ── Sidebar: datasource management ────────────────────────────────────────────
with st.sidebar:
    st.header("Data Sources")

    @st.cache_data(ttl=15)
    def get_datasources():
        try:
            r = httpx.get(f"{API}/datasources/", timeout=5)
            r.raise_for_status()
            return r.json()
        except Exception:
            return []

    sources = get_datasources()
    source_map = {s["name"]: s for s in sources}

    with st.expander("+ Connect a database"):
        ds_name = st.text_input("Name")
        ds_desc = st.text_input("Description")
        ds_conn = st.text_input("Connection string", placeholder="sqlite:///path/to/db.db")
        if st.button("Connect"):
            resp = httpx.post(f"{API}/datasources/", json={"name": ds_name, "description": ds_desc, "connection_string": ds_conn}, timeout=10)
            if resp.status_code == 201:
                st.success("Connected!")
                st.cache_data.clear()
                st.rerun()
            else:
                st.error(resp.json().get("detail", "Error"))

    st.divider()
    selected_name = st.selectbox("Active datasource", list(source_map.keys()) or ["—"])
    active_ds = source_map.get(selected_name)

    if active_ds:
        st.caption(f"Dialect: `{active_ds['dialect']}` · Tables: {active_ds['table_count']}")


if not active_ds:
    st.info("Connect a database in the sidebar to get started.\n\n**Quick start:** run `python sample_data/seed.py` then connect with `sqlite:///sample_data/ecommerce.db`")
    st.stop()

tab_query, tab_schema, tab_history = st.tabs(["💬 Ask", "🗂 Schema", "📋 History"])

# ── Query tab ─────────────────────────────────────────────────────────────────
with tab_query:
    example_questions = [
        "Top 10 customers by total spend",
        "Monthly revenue in 2023",
        "Products with the most orders",
        "Average order value by region",
        "Orders placed today",
    ]

    col_left, col_right = st.columns([3, 1])
    with col_right:
        example = st.selectbox("Example questions", [""] + example_questions)

    with col_left:
        question = st.text_input("Ask a question about your data", value=example or "")

    if st.button("Run", type="primary") and question:
        with st.spinner("Generating SQL and running query…"):
            resp = httpx.post(
                f"{API}/query/",
                json={"question": question, "datasource_id": active_ds["id"]},
                timeout=60,
            )

        if resp.status_code != 200:
            st.error(resp.json().get("detail", "Query failed"))
        else:
            data = resp.json()

            # Metadata bar
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Rows", data["row_count"])
            c2.metric("Time (ms)", data["execution_ms"])
            c3.metric("SQL corrections", data["correction_attempts"])
            c4.metric("Chart", data["chart_type"])

            if data["truncated"]:
                st.warning(f"Results truncated to first {len(data['rows'])} rows.")

            # Generated SQL
            with st.expander("Generated SQL"):
                st.code(data["sql"], language="sql")

            # Results + chart
            if data["columns"] and data["rows"]:
                df = pd.DataFrame(data["rows"], columns=data["columns"])

                chart_type = data["chart_type"]
                if chart_type == "metric" and len(df) == 1 and len(df.columns) == 1:
                    st.metric("Result", df.iloc[0, 0])
                elif chart_type == "bar" and len(df.columns) >= 2:
                    fig = px.bar(df, x=df.columns[0], y=df.columns[1], title=question)
                    st.plotly_chart(fig, use_container_width=True)
                elif chart_type == "line" and len(df.columns) >= 2:
                    fig = px.line(df, x=df.columns[0], y=df.columns[1], title=question)
                    st.plotly_chart(fig, use_container_width=True)
                elif chart_type == "pie" and len(df.columns) >= 2:
                    fig = px.pie(df, names=df.columns[0], values=df.columns[1], title=question)
                    st.plotly_chart(fig, use_container_width=True)
                elif chart_type == "scatter" and len(df.columns) >= 2:
                    fig = px.scatter(df, x=df.columns[0], y=df.columns[1], title=question)
                    st.plotly_chart(fig, use_container_width=True)
                elif chart_type == "histogram":
                    fig = px.histogram(df, x=df.columns[0], title=question)
                    st.plotly_chart(fig, use_container_width=True)

                st.subheader("Data")
                st.dataframe(df, use_container_width=True, hide_index=True)

# ── Schema tab ────────────────────────────────────────────────────────────────
with tab_schema:
    st.subheader(f"Schema — {active_ds['name']}")
    schema_resp = httpx.get(f"{API}/datasources/{active_ds['id']}/schema", timeout=10)
    if schema_resp.status_code == 200:
        schema = schema_resp.json()
        st.caption(f"Dialect: {schema['dialect']} · {len(schema['tables'])} tables")
        for table in schema["tables"]:
            with st.expander(f"{table['name']}  (~{table['row_estimate']:,} rows)"):
                tdf = pd.DataFrame(table["columns"])
                st.dataframe(tdf, use_container_width=True, hide_index=True)
    else:
        st.error("Could not load schema")

# ── History tab ───────────────────────────────────────────────────────────────
with tab_history:
    st.subheader("Query History")
    hist_resp = httpx.get(f"{API}/query/history", params={"datasource_id": active_ds["id"]}, timeout=5)
    if hist_resp.status_code == 200:
        records = hist_resp.json()
        if records:
            hist_df = pd.DataFrame(records)[
                ["question", "status", "row_count", "execution_ms", "correction_attempts", "chart_type", "created_at"]
            ]
            st.dataframe(hist_df, use_container_width=True, hide_index=True)
        else:
            st.info("No queries yet.")
