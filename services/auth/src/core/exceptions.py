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
        self.message = message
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

    default_headers: ClassVar[dict[str, str]] = {
        "WWW-Authenticate": "Bearer",
    }


class InvalidRefreshTokenError(AuthError):
    """Недействительный или просроченный refresh-токен."""


class InvalidCredentialsError(AuthError):
    """Неверный логин или пароль."""


class UserInactiveError(AuthError):
    """Пользователь деактивирован."""


class RateLimitExceeded(DomainError):
    """Исключение при превышении лимита запросов."""

    status_code: ClassVar[HTTPStatus] = HTTPStatus.TOO_MANY_REQUESTS

    def __init__(self, retry_after: int) -> None:
        """Инициализировать исключение с временем ожидания повторной попытки."""

        self.retry_after = max(1, retry_after)

        super().__init__(
            "Слишком много запросов. Повторите позже.",
            headers={"Retry-After": str(self.retry_after)},
        )
