"""
Schema introspection — reads table/column/type info from a live DB connection
and formats it compactly for LLM prompts.
"""
from dataclasses import dataclass, field

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


@dataclass
class ColumnInfo:
    name: str
    type: str
    nullable: bool
    primary_key: bool


@dataclass
class TableInfo:
    name: str
    columns: list[ColumnInfo] = field(default_factory=list)
    row_estimate: int = 0
    sample_values: dict[str, list] = field(default_factory=dict)


@dataclass
class SchemaInfo:
    tables: list[TableInfo]
    dialect: str

    @property
    def table_names(self) -> list[str]:
        return [t.name for t in self.tables]


def introspect_schema(engine: Engine, sample_rows: int = 3) -> SchemaInfo:
    """Reflect all tables and optionally pull sample values for context."""
    inspector = inspect(engine)
    dialect = engine.dialect.name

    table_names = inspector.get_table_names()
    tables = []

    for table_name in table_names:
        pk_cols = {c["name"] for c in inspector.get_pk_constraint(table_name).get("constrained_columns", [])}
        cols = []
        for col in inspector.get_columns(table_name):
            cols.append(ColumnInfo(
                name=col["name"],
                type=str(col["type"]),
                nullable=col.get("nullable", True),
                primary_key=col["name"] in pk_cols,
            ))

        row_estimate = 0
        sample_values: dict[str, list] = {}
        try:
            with engine.connect() as conn:
                result = conn.execute(text(f'SELECT COUNT(*) FROM "{table_name}"'))
                row_estimate = result.scalar() or 0

                if cols and sample_rows > 0:
                    col_names = ", ".join(f'"{c.name}"' for c in cols[:8])
                    rows = conn.execute(
                        text(f'SELECT {col_names} FROM "{table_name}" LIMIT {sample_rows}')
                    ).fetchall()
                    if rows:
                        for i, col in enumerate(cols[:8]):
                            vals = list({str(r[i]) for r in rows if r[i] is not None})[:3]
                            if vals:
                                sample_values[col.name] = vals
        except Exception:
            pass

        tables.append(TableInfo(name=table_name, columns=cols, row_estimate=row_estimate, sample_values=sample_values))

    return SchemaInfo(tables=tables, dialect=dialect)


def format_schema_for_prompt(schema: SchemaInfo, max_tables: int = 20) -> str:
    """Render schema as a compact string suitable for an LLM system prompt."""
    lines = [f"Database dialect: {schema.dialect}", ""]

    for table in schema.tables[:max_tables]:
        row_info = f"  -- ~{table.row_estimate:,} rows" if table.row_estimate else ""
        lines.append(f"TABLE {table.name}{row_info}")
        for col in table.columns:
            pk = " PK" if col.primary_key else ""
            null = "" if col.nullable else " NOT NULL"
            sample = ""
            if col.name in table.sample_values:
                vals = ", ".join(repr(v) for v in table.sample_values[col.name])
                sample = f"  -- e.g. {vals}"
            lines.append(f"  {col.name}  {col.type}{pk}{null}{sample}")
        lines.append("")

    if len(schema.tables) > max_tables:
        lines.append(f"... and {len(schema.tables) - max_tables} more tables (not shown)")

    return "\n".join(lines)
