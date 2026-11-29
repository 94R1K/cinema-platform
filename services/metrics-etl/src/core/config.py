"""Настройки процесса переноса метрик в ClickHouse."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Адреса зависимостей и ограничения одного ETL-процесса."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE if ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    kafka_bootstrap_servers: str = Field(default="kafka:9092", min_length=1)
    kafka_consumer_group: str = Field(default="metrics-clickhouse-v1", min_length=1)
    clickhouse_url: str = Field(default="http://clickhouse:8123", min_length=1)
    clickhouse_database: str = Field(default="metrics", pattern=r"^[a-z_]+$")
    clickhouse_user: str = Field(default="metrics", min_length=1)
    clickhouse_password: SecretStr
    batch_size: int = Field(default=500, ge=1, le=5000)
    poll_timeout_ms: int = Field(default=5000, ge=100, le=60000)
    retry_delay_seconds: float = Field(default=2, gt=0, le=60)


settings = Settings()
