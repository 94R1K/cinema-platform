"""Маршруты уведомлений и документация HTTP-контракта."""

from typing import Annotated, Any

from fastapi import APIRouter, Body

from api.dependencies import ServiceDependency
from schemas.notifications import (
    Accepted,
    BrokerError,
    Event,
    Health,
    InvalidRequest,
    Mailing,
)


router = APIRouter(prefix="/api/v1/notifications")


BROKER_ERROR = {
    "model": BrokerError,
    "description": "Нет связи с RabbitMQ или брокер не подтвердил приём заявки.",
    "content": {
        "application/json": {"example": {"detail": "Нет подтверждения RabbitMQ"}}
    },
}


@router.get(
    "/health",
    tags=["Состояние сервиса"],
    response_model=Health,
    summary="Проверить готовность API",
    response_description="Канал RabbitMQ открыт, API готов принимать заявки.",
    responses={
        200: {"content": {"application/json": {"example": {"status": "ok"}}}},
        503: BROKER_ERROR,
    },
)
async def health(service: ServiceDependency) -> dict[str, str]:
    """Проверяет состояние канала RabbitMQ без отправки тестового сообщения.

    Параметры не требуются. Поле `status` со значением `ok` означает, что
    API открыл канал и настроил очереди. Во время подключения или после потери
    канала метод возвращает `503`.
    """
    service.check_ready()
    return {"status": "ok"}


errors: dict[int | str, dict[str, Any]] = {
    422: {
        "model": InvalidRequest,
        "description": "Исправьте ошибки в полях заявки и повторите запрос.",
        "content": {
            "application/json": {
                "example": {
                    "detail": [
                        {
                            "loc": ["body", "request_id"],
                            "msg": "Поле обязательно",
                            "type": "missing",
                        }
                    ]
                }
            }
        },
    },
    503: BROKER_ERROR,
}


@router.post(
    "/events",
    tags=["Уведомления"],
    summary="Сообщить о событии в кинотеатре",
    status_code=202,
    response_description="RabbitMQ принял событие в очередь.",
    responses=errors,
)
async def events(
    event: Annotated[
        Event,
        Body(
            title="Событие",
            discriminator="operation",
            description="Укажите UUID заявки, название операции и данные события.",
            openapi_examples={
                "registration": {
                    "summary": "Регистрация пользователя",
                    "value": {
                        "request_id": "1411728b-7169-4376-988d-c5f629174c12",
                        "operation": "user.registered",
                        "data": {"user_id": "4b357c01-7c7c-4c61-a559-3f67c8215b73"},
                    },
                },
                "film": {
                    "summary": "Добавление фильма",
                    "value": {
                        "request_id": "d23d993b-72ac-4cc0-bcb0-b769984f0303",
                        "operation": "film.created",
                        "data": {"film_id": "10da8c32-1a2c-4c50-a687-b2a69f2b7c82"},
                    },
                },
            },
        ),
    ],
    service: ServiceDependency,
) -> Accepted:
    """Передаёт событие в очередь для автоматического выбора шаблона и каналов.

    Поле `operation` определяет состав объекта `data` и получателей.

    * `user.registered` — укажите `data.user_id` для приветствия нового пользователя.
    * `film.created` — укажите `data.film_id` для объявления всем пользователям.

    API проверяет формат UUID. Воркер проверяет существование объектов после
    получения заявки. Ответ `202` подтверждает только приём события в очередь.
    """
    await service.submit(event)
    return Accepted(request_id=event.request_id)


@router.post(
    "/mailings",
    tags=["Уведомления"],
    summary="Запустить рассылку по шаблону",
    status_code=202,
    response_description="RabbitMQ принял заявку на рассылку.",
    responses=errors,
)
async def mailings(
    mailing: Annotated[
        Mailing,
        Body(
            title="Рассылка",
            description="Укажите версию шаблона, аудиторию, каналы и данные рассылки.",
            openapi_examples={
                "selected": {
                    "summary": "Письмо выбранному пользователю",
                    "value": {
                        "request_id": "765a7dfe-99c0-4a2d-bfb1-cb508a0f04f4",
                        "template_version_id": "6f69c4a0-0424-4b79-94f8-a7824da0bc31",
                        "recipients": {
                            "type": "users",
                            "user_ids": ["4b357c01-7c7c-4c61-a559-3f67c8215b73"],
                        },
                        "channels": ["email"],
                        "data": {},
                    },
                },
                "all": {
                    "summary": "Объявление о фильме для всех пользователей",
                    "value": {
                        "request_id": "e8202434-9ed1-49ea-8163-ff35020cc5fe",
                        "template_version_id": "6f69c4a0-0424-4b79-94f8-a7824da0bc31",
                        "recipients": {"type": "all"},
                        "channels": ["websocket", "push"],
                        "data": {"film_id": "10da8c32-1a2c-4c50-a687-b2a69f2b7c82"},
                    },
                },
            },
        ),
    ],
    service: ServiceDependency,
) -> Accepted:
    """Создаёт одну заявку для ручной рассылки или одного запуска по расписанию.

    * В `template_version_id` передайте UUID выбранной версии шаблона.
    * В `recipients` укажите `{"type": "all"}` для всех пользователей или
      `type=users` с непустым списком уникальных UUID в `user_ids`.
    * В `channels` укажите без повторов `email`, `websocket` и `push`.
    * В `data` передайте `film_id` или пустой объект `{}`.

    Для каждого запуска по расписанию создавайте новый `request_id`.
    Ответ `202` подтверждает приём заявки. Доставка выполняется асинхронно.
    """
    await service.submit(mailing)
    return Accepted(request_id=mailing.request_id)
