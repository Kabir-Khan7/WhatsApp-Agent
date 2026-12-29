from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # App
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8080
    log_level: str = "INFO"

    # WAHA Core (WhatsApp Gateway)
    waha_base_url: str = "http://localhost:3000"
    waha_session: str = "default"
    waha_api_key: str
    webhook_secret: str

    # Group & Trigger Rules
    allowed_group_id: str = ""
    bot_mention_id: str = "167409268871363"
    human_escalation_phone_e164: str = ""

    # Agent State Database
    database_url: str = "sqlite+aiosqlite:///./data/mis_agent.db"

    # Latency & Rate Limits
    slow_ack_seconds: float = 3.0
    mis_api_timeout_seconds: float = 15.0
    rate_limit_per_sender_per_min: int = 5
    rate_limit_group_per_min: int = 20
    inline_max_rows: int = 10

    # MIS API (strict read-only)
    mis_api_base_url: str = ""
    mis_api_read_key: str = ""
    MIS_API_USER_ID: str = ""
    MIS_API_PASSWORD: str = ""
    MIS_API_TOKEN_PATH: str = "/api/token/generate"

    # Gemini API
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    llm_provider: str = "gemini"
    llm_model: str = ""
    llm_api_key: str = ""
    llm_base_url: str = ""
    ollama_base_url: str = "http://localhost:11434"

    mssql_server: str = "10.0.0.45"
    mssql_port: int = 1433
    mssql_database: str = "MobilelinkDB"
    mssql_user: str = "Kabir"
    mssql_password: str = "Khurshid@123"
    mssql_driver: str = "ODBC Driver 18 for SQL Server"
    mssql_encrypt: str = "yes"
    mssql_trust_server_cert: str = "yes"
    mssql_readonly_intent: str = "no"
    mssql_query_timeout_seconds: int = 8

    qdrant_url: str = "http://localhost:6333"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
