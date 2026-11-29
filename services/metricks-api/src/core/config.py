"""Настройки сервиса метрик."""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Параметры приложения и подключения к Kafka."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE if ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    project_name: str = "Metrics API"
    kafka_bootstrap_servers: str = Field(default="kafka:9092", min_length=1)


settings = Settings()
