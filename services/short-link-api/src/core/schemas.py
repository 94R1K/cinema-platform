from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .config import settings


class ShortLinkSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    full_url: str = Field(..., description="Уникальный исходный адрес")
    code: str = Field(..., description="Восемь случайных латинских букв и цифр")


class LinkData(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        parsed = urlparse(value)

        if parsed.scheme != "https":
            raise ValueError("Сокращать можно только HTTPS-ссылки")

        host = (parsed.hostname or "").lower()
        if host not in settings.allowed_domains:
            raise ValueError(f"Домен '{host}' не входит в список разрешённых")

        return value


class ShortLink(BaseModel):
    short_url: str = Field(..., description="Уникальный исходный адрес")
