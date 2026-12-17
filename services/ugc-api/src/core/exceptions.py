from http import HTTPStatus
from typing import ClassVar


class ApplicationError(Exception):
    """Базовое исключение приложения."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.INTERNAL_SERVER_ERROR
    headers: ClassVar[dict[str, str]] = {}


class DomainError(ApplicationError):
    """Базовое исключение бизнес-логики."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.BAD_REQUEST


class AuthError(DomainError):
    """Базовое исключение аутентификации."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.UNAUTHORIZED


class ForbiddenError(DomainError):
    """Нет прав."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.FORBIDDEN


class NotFoundError(DomainError):
    """Сущность не найдена."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.NOT_FOUND


class ConflictError(DomainError):
    """Конфликт при создании, обновлении или удалении сущности."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.CONFLICT


class InvalidAccessTokenError(AuthError):
    """Недействительный или просроченный access-токен."""

    headers: ClassVar[dict[str, str]] = {"WWW-Authenticate": "Bearer"}


class InvalidCredentialsError(AuthError):
    """Неверный логин или пароль."""


class UserInactiveError(AuthError):
    """Пользователь деактивирован."""


class ServiceUnavailableError(ApplicationError):
    """Внешний сервис недоступен."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.SERVICE_UNAVAILABLE


class AuthServiceUnavailableError(ServiceUnavailableError):
    """Auth Service недоступен."""


class ContentServiceUnavailableError(ServiceUnavailableError):
    """Content Service недоступен."""
