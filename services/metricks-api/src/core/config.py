"""Настройки сервиса метрик."""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Параметры приложения и подключений к Kafka и Redis."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE if ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_algorithm: Literal["RS256"] = "RS256"
    jwt_public_key_path: Path

    project_name: str = "Metrics API"
    kafka_bootstrap_servers: str = Field(default="kafka:9092", min_length=1)
    redis_url: str = Field(default="redis://redis:6379/0", min_length=1)

    @property
    def jwt_public_key(self) -> str:
        return self.jwt_public_key_path.read_text()


settings = Settings()
