"""Проверки сервиса уведомлений без HTTP и RabbitMQ."""

import json
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock
from uuid import uuid4

from core.publisher import Publisher, Unavailable
from schemas.notifications import AllUsers, EmptyData, FilmCreated, FilmData, Mailing
from services.notifications import NotificationService


class NotificationServiceTests(IsolatedAsyncioTestCase):
    """Проверяет взаимодействие сервиса с интерфейсом издателя.

    Подмена издателя позволяет исследовать подготовленное сообщение до
    передачи в транспорт и воспроизвести потерю подтверждения.
    """

    def setUp(self) -> None:
        """Подготовить сервис и две независимые заявки.

        Каждая проверка получает новый экземпляр издателя и уникальные
        идентификаторы для события и рассылки.
        """
        self.publisher = Mock(spec=Publisher)
        self.service = NotificationService(self.publisher)
        self.event = FilmCreated(
            request_id=uuid4(), operation="film.created", data=FilmData(film_id=uuid4())
        )
        self.mailing = Mailing(
            request_id=uuid4(),
            template_version_id=uuid4(),
            recipients=AllUsers(type="all"),
            channels=["email"],
            data=EmptyData(),
        )

    async def test_message_format(self) -> None:
        """Проверить формат сообщения на границе с издателем.

        Оба вида заявок сохраняют исходные поля и UUID. Единственное
        дополнительное поле сообщает воркеру, как обработать заявку.
        """
        for kind, request in (("event", self.event), ("mailing", self.mailing)):
            with self.subTest(kind=kind):
                self.publisher.publish.reset_mock()
                await self.service.submit(request)
                self.publisher.publish.assert_awaited_once()
                message_id, body = self.publisher.publish.await_args.args
                self.assertEqual(message_id, str(request.request_id))
                self.assertEqual(
                    json.loads(body), {"type": kind, **request.model_dump(mode="json")}
                )

    async def test_failed_publication(self) -> None:
        """Передать ошибку издателя вызывающему коду без повторной отправки.

        При потере подтверждения сообщение могло попасть в очередь.
        Решение о повторной отправке остаётся за клиентом.
        """
        self.publisher.publish.side_effect = Unavailable
        with self.assertRaises(Unavailable):
            await self.service.submit(self.event)
        self.publisher.publish.assert_awaited_once()

    def test_readiness(self) -> None:
        """Проверить готовность при смене состояния издателя.

        Сервис должен видеть восстановление соединения без пересоздания
        экземпляра и без публикации пробных сообщений.
        """
        self.publisher.ready = False
        with self.assertRaises(Unavailable):
            self.service.check_ready()
        self.publisher.ready = True
        self.service.check_ready()
        self.publisher.publish.assert_not_called()
