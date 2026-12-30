from pathlib import Path
from typing import Any, Literal

from pydantic import Field, PrivateAttr, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    short_link_base_url: str
    allowed_domains: frozenset[str]

    @field_validator("allowed_domains", mode="before")
    @classmethod
    def parse_allowed_domains(cls, value):
        if isinstance(value, str):
            return frozenset(
                domain.strip().lower() for domain in value.split(",") if domain.strip()
            )
        return value

    jwt_algorithm: Literal["RS256"] = "RS256"
    jwt_public_key_path: Path
    _jwt_public_key: str = PrivateAttr()

    project_name: str = "ShortLink API"

    # Auth Service
    auth_service_url: str = Field(min_length=1)
    auth_service_internal_api_key: SecretStr

    # PostgreSQL
    postgres_host: str = Field(min_length=1)
    postgres_port: int = Field(default=5432, ge=1, le=65535)
    postgres_db: str = Field(min_length=1)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)

    # SQLAlchemy
    sqlalchemy_log_level: Literal["INFO", "WARNING"] = "WARNING"
    sqlalchemy_hide_parameters: bool = True

    # Jaeger
    jaeger_host: str = Field(min_length=1)
    jaeger_port: int = Field(default=4317, ge=1, le=65535)
    jaeger_insecure: bool = True

    def model_post_init(self, _context: Any, /) -> None:
        self._jwt_public_key = self.jwt_public_key_path.read_text()

    @property
    def jwt_public_key(self) -> str:
        return self._jwt_public_key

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
