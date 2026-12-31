"""Зависимости обработчиков API уведомлений."""

from typing import Annotated

from fastapi import Depends, Request

from services.notifications import NotificationService


async def get_notification_service(request: Request) -> NotificationService:
    """Получить сервис уведомлений из состояния текущего приложения.

    Все запросы используют один экземпляр сервиса, созданный при запуске.
    Для тестов зависимость можно заменить через dependency_overrides.
    """
    return request.app.state.notification_service


ServiceDependency = Annotated[NotificationService, Depends(get_notification_service)]
