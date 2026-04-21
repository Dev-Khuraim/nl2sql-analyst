"""
NL→SQL generator with self-healing retry loop.

Pass 1: Generate SQL from question + schema.
Pass N: If execution fails, feed (failed_sql, error) back to LLM for correction.
Stops at max_correction_attempts or first success.
"""
import logging
import re
from dataclasses import dataclass, field

from langchain_core.messages import HumanMessage, SystemMessage

from app.config import get_settings

logger = logging.getLogger(__name__)

_SYSTEM = """\
You are an expert SQL analyst. Your task is to convert natural language questions
into correct, executable SQL SELECT queries.

Rules:
- Write ONLY a SELECT statement — no INSERT, UPDATE, DELETE, DROP, etc.
- Use the exact table and column names from the schema (case-sensitive).
- Prefer JOINs over subqueries when both are valid.
- Always add a LIMIT clause (default LIMIT 100) unless the question asks for all rows
  or an aggregate (COUNT, SUM, AVG, etc.) that returns a single row.
- Return ONLY the SQL query — no explanation, no markdown fences, no comments.

{dialect_hint}

Schema:
{schema}
"""

_CORRECT_SYSTEM = """\
You are an expert SQL debugger. A previous SQL query failed with an error.
Fix the query so it executes correctly against the schema below.

Rules: same as before — only SELECT, exact names, LIMIT clause, no markdown.

Schema:
{schema}
"""

_HUMAN = "Question: {question}"

_CORRECT_HUMAN = """\
Failed SQL:
{sql}

Error:
{error}

Corrected SQL:"""

_SQL_FENCE = re.compile(r"```(?:sql)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


def _extract_sql(text: str) -> str:
    m = _SQL_FENCE.search(text)
    if m:
        return m.group(1).strip()
    return text.strip()


def _get_llm():
    s = get_settings()
    if s.llm_provider == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=s.llm_model, anthropic_api_key=s.anthropic_api_key)
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=s.llm_model, openai_api_key=s.openai_api_key, temperature=0)


@dataclass
class GenerationResult:
    sql: str
    correction_attempts: int = 0
    history: list[dict] = field(default_factory=list)


def generate_sql(question: str, schema_text: str, dialect: str = "sqlite") -> GenerationResult:
    s = get_settings()
    llm = _get_llm()

    dialect_hints = {
        "postgresql": "Use PostgreSQL syntax. For date functions use EXTRACT, DATE_TRUNC, etc.",
        "mysql": "Use MySQL syntax. Use BACKTICK quoting for reserved words.",
        "sqlite": "Use SQLite syntax. date() and strftime() for dates.",
    }
    hint = dialect_hints.get(dialect, "")

    system = _SYSTEM.format(schema=schema_text, dialect_hint=hint)
    messages = [SystemMessage(content=system), HumanMessage(content=_HUMAN.format(question=question))]

    response = llm.invoke(messages)
    sql = _extract_sql(response.content)

    return GenerationResult(sql=sql, correction_attempts=0)


def correct_sql(failed_sql: str, error: str, schema_text: str) -> str:
    llm = _get_llm()
    system = _CORRECT_SYSTEM.format(schema=schema_text)
    messages = [
        SystemMessage(content=system),
        HumanMessage(content=_CORRECT_HUMAN.format(sql=failed_sql, error=error)),
    ]
    response = llm.invoke(messages)
    return _extract_sql(response.content)
