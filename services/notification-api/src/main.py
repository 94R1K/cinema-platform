"""Сборка приложения и управление ресурсами API уведомлений."""

import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from api.exception_handlers import unavailable
from api.routers.notifications import router
from core.config import Settings
from core.logger import filter_driver_logs
from core.publisher import Unavailable
from infrastructure.rabbitmq import RabbitMQPublisher
from services.notifications import NotificationService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Собрать сервис уведомлений и запустить подключение к брокеру в фоне.

    Во время подключения приложение может отвечать на проверки готовности.
    При остановке отменяет задачу издателя и ждёт закрытия соединения.
    """
    publisher = RabbitMQPublisher(Settings())
    app.state.notification_service = NotificationService(publisher)
    with filter_driver_logs():
        task = asyncio.create_task(publisher.run())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


app = FastAPI(
    title="API уведомлений",
    description=(
        "Внутренний сервис кинотеатра принимает события и заявки на рассылку. "
        "Доступ ограничен сетями Docker Compose. Токен не требуется.\n\n"
        "Для каждой новой заявки создайте уникальный `request_id`. "
        "Если ответ потерялся или получен код `503`, повторите исходный запрос "
        "с тем же идентификатором.\n\n"
        "**Внимание.** Отправка запроса из Swagger UI создаёт настоящую заявку. "
        "Событие `film.created` и рассылка с `type=all` охватывают всех пользователей."
    ),
    lifespan=lifespan,
)
app.add_exception_handler(Unavailable, unavailable)
app.include_router(router)
