from http import HTTPStatus
from typing import ClassVar


class ApplicationError(Exception):
    """Базовое исключение приложения."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.INTERNAL_SERVER_ERROR
    default_headers: ClassVar[dict[str, str]] = {}

    def __init__(
        self,
        message: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.headers = {
            **type(self).default_headers,
            **(headers or {}),
        }
        super().__init__(message)


class DomainError(ApplicationError):
    """Базовое исключение бизнес-логики."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.BAD_REQUEST


class AuthError(DomainError):
    """Базовое исключение аутентификации."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.UNAUTHORIZED


class InvalidAccessTokenError(AuthError):
    """Недействительный или просроченный access-токен."""


class InvalidCredentialsError(AuthError):
    """Неверный логин или пароль."""


class UserInactiveError(AuthError):
    """Пользователь деактивирован."""


class ForbiddenError(DomainError):
    """Нет прав."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.FORBIDDEN


class NotFoundError(DomainError):
    """Сущность не найдена."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.NOT_FOUND


class ConflictError(DomainError):
    """Конфликт при создании, обновлении или удалении сущности."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.CONFLICT


class InfrastructureError(ApplicationError):
    """Базовое исключение инфраструктурных ошибок."""


class AuthServiceUnavailableError(InfrastructureError):
    """Auth Service недоступен или вернул ошибку."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.SERVICE_UNAVAILABLE
