from pathlib import Path
from typing import Any, Literal

from pydantic import Field, PrivateAttr, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE if ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Название проекта
    project_name: str = Field(min_length=1)

    # Auth Service
    auth_service_url: str = Field(min_length=1)
    auth_service_internal_api_key: SecretStr

    jwt_algorithm: Literal["RS256"] = "RS256"
    jwt_public_key_path: Path
    _jwt_public_key: str = PrivateAttr()

    # PostgreSQL
    postgres_host: str = Field(min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(min_length=1)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)

    # Elasticsearch
    elasticsearch_host: str = Field(min_length=1)
    elasticsearch_port: int = Field(ge=1, le=65535)

    # Redis
    redis_host: str = Field(min_length=1)
    redis_port: int = Field(default=6379, ge=1, le=65535)
    redis_db: int = Field(default=0, ge=0)

    def model_post_init(self, _context: Any, /) -> None:
        self._jwt_public_key = self.jwt_public_key_path.read_text()

    @property
    def jwt_public_key(self) -> str:
        return self._jwt_public_key

    @property
    def elasticsearch_url(self) -> str:
        return f"http://{self.elasticsearch_host}:{self.elasticsearch_port}"

    @property
    def postgres_url(self) -> URL:
        return URL.create(
            drivername="postgresql+asyncpg",
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
        )


settings = Settings()
