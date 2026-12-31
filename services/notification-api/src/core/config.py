"""Настройки API уведомлений."""

from pydantic import PositiveFloat, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Параметры подключения к RabbitMQ из окружения и локального файла .env.

    Имя пользователя и пароль обязательны. Адрес по умолчанию соответствует
    сервису RabbitMQ в Docker Compose. Параметр publish_timeout ограничивает
    время ожидания подтверждения одной публикации в секундах.
    """

    model_config = SettingsConfigDict(env_file=".env")
    rabbitmq_host: str = "rabbitmq"
    rabbitmq_port: int = 5672
    rabbitmq_default_user: str
    rabbitmq_default_pass: SecretStr
    publish_timeout: PositiveFloat = 5
