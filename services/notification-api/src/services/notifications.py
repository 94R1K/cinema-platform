"""Подготовка заявок для обработки воркером уведомлений."""

import json

from core.publisher import Publisher, Unavailable
from schemas.notifications import Event, Mailing


class NotificationService:
    """Обрабатывает проверенные заявки и формирует сообщения для воркера.

    Определяет вид заявки по её модели и сохраняет идентификатор заявки
    при публикации. Использует общий интерфейс издателя для отправки и
    проверки готовности.
    """

    def __init__(self, publisher: Publisher):
        self._publisher = publisher

    def check_ready(self) -> None:
        """Проверить возможность приёма заявок без отправки сообщения.

        Если издатель ещё не подключился или потерял соединение,
        возбуждает Unavailable.
        """
        if not self._publisher.ready:
            raise Unavailable

    async def submit(self, request: Event | Mailing) -> None:
        """Передать одну заявку на обработку и дождаться подтверждения.

        Добавляет поле type к исходным данным и использует request_id как
        идентификатор сообщения. При отсутствии подтверждения передаёт
        исключение Unavailable вызывающему коду без повторной публикации.
        """
        kind = "mailing" if isinstance(request, Mailing) else "event"
        payload = {"type": kind, **request.model_dump(mode="json")}
        await self._publisher.publish(
            str(request.request_id), json.dumps(payload).encode()
        )
