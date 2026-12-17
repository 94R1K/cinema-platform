from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote, urlencode

from pydantic import Field, PrivateAttr, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE if ENV_FILE.is_file() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    jwt_algorithm: Literal["RS256"] = "RS256"
    jwt_public_key_path: Path
    _jwt_public_key: str = PrivateAttr()

    # Название проекта
    project_name: str = Field(min_length=1)

    # Auth Service
    auth_service_url: str = Field(min_length=1)
    auth_service_internal_api_key: SecretStr

    # Content Service
    content_service_url: str = Field(min_length=1)

    # MongoDB
    mongo_host: str = "mongodb"
    mongo_port: int = 27017

    ugc_database: str = "ugc"
    ugc_username: str
    ugc_password: SecretStr
    ugc_auth_source: str = "ugc"

    sentry_dsn: str

    def model_post_init(self, _context: Any, /) -> None:
        self._jwt_public_key = self.jwt_public_key_path.read_text()

    @property
    def jwt_public_key(self) -> str:
        return self._jwt_public_key

    @property
    def mongo_dsn(self) -> str:
        username = quote(self.ugc_username, safe="")
        password = quote(self.ugc_password.get_secret_value(), safe="")
        database = quote(self.ugc_database, safe="")

        auth_params = urlencode(
            {
                "authSource": self.ugc_auth_source,
            }
        )

        return (
            f"mongodb://{username}:{password}"
            f"@{self.mongo_host}:{self.mongo_port}/{database}"
            f"?{auth_params}"
        )


settings = Settings()
