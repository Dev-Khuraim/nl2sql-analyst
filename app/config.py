from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── LLM ───────────────────────────────────────────────────────────────────
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    llm_provider: str = "openai"              # "openai" | "anthropic"
    llm_model: str = "gpt-4o"                 # gpt-4o recommended for SQL accuracy

    # ── App database (stores datasources + query history) ─────────────────────
    app_database_url: str = "sqlite:///./data/nl2sql.db"

    # ── SQL generation behaviour ──────────────────────────────────────────────
    max_correction_attempts: int = 3          # self-healing retry limit
    max_result_rows: int = 500                # cap returned rows for safety
    query_timeout_seconds: int = 30

    model_config = {"env_file": ".env", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
