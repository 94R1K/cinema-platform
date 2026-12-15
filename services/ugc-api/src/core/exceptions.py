class DomainError(Exception):
    """Базовый класс для всех бизнес-ошибок. Не знает про HTTP."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class AuthError(DomainError):
    """Базовое исключение аутентификации."""


class InvalidAccessTokenError(AuthError):
    """Недействительный или просроченный access-токен."""


class InvalidCredentialsError(AuthError):
    """Неверный логин или пароль."""


class UserInactiveError(AuthError):
    """Пользователь деактивирован."""


class ForbiddenError(DomainError):
    """Нет прав"""


class NotFoundError(DomainError):
    """Сущность не найдена"""


class ConflictError(DomainError):
    """Конфликт при создании, обновлении или удалении сущности"""
