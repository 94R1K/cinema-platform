"""Проверки HTTP-контракта и публикации уведомлений без внешнего брокера."""

import asyncio
import json
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

import httpx
from aio_pika import DeliveryMode
from pamqp.commands import Basic
from pydantic import SecretStr

from core.config import Settings
from infrastructure.rabbitmq import QUEUE, RabbitMQPublisher
from main import app
from services.notifications import NotificationService


PREFIX = "/api/v1/notifications"


EVENT: dict[str, object] = {
    "request_id": str(uuid4()),
    "operation": "user.registered",
    "data": {"user_id": str(uuid4())},
}
FILM = {"film_id": str(uuid4())}
USER = str(uuid4())
MAILING: dict[str, object] = {
    "request_id": str(uuid4()),
    "template_version_id": str(uuid4()),
    "recipients": {"type": "all"},
    "channels": ["email", "push", "websocket"],
    "data": {},
}


class ApiTests(IsolatedAsyncioTestCase):
    """Проверяет API уведомлений с заменой сетевых вызовов RabbitMQ.

    Запросы проходят через FastAPI и настоящие схемы валидации.
    Подмена обменника позволяет проверить сообщения до отправки в сеть.
    """

    async def asyncSetUp(self) -> None:
        """Подготовить отдельный клиент и издателя для каждого теста.

        По умолчанию канал открыт и брокер подтверждает сообщения. После теста
        клиент закрывается, а издатель удаляется из состояния приложения.
        """
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=f"http://test{PREFIX}/"
        )
        self.addAsyncCleanup(self.client.aclose)
        settings = Settings(
            rabbitmq_default_user="test", rabbitmq_default_pass=SecretStr("test")
        )
        self.publisher = RabbitMQPublisher(settings)
        self.publish = AsyncMock(return_value=Basic.Ack())
        self.publisher.channel = Mock(is_closed=False)
        self.publisher.exchange = Mock(publish=self.publish)
        app.state.notification_service = NotificationService(self.publisher)
        self.addCleanup(delattr, app.state, "notification_service")

    async def test_reconnection_logs(self) -> None:
        """Проверить сообщения при потере и восстановлении соединения.

        После закрытия канала две попытки подключения завершаются ошибкой.
        Предупреждение должно появиться один раз без трассировки исключения.
        """
        connection = AsyncMock()
        connection.__aenter__.return_value = connection
        channel = Mock()
        connection.channel.return_value = channel
        closed = asyncio.get_running_loop().create_future()
        closed.set_result(None)
        channel.closed.side_effect = [closed, asyncio.CancelledError]
        with (
            patch(
                "infrastructure.rabbitmq.aio_pika.connect",
                side_effect=[connection, ConnectionError, ConnectionError, connection],
            ),
            patch("infrastructure.rabbitmq.declare_topology"),
            patch("infrastructure.rabbitmq.asyncio.sleep"),
            self.assertLogs("uvicorn.error.broker", level="INFO") as logs,
            self.assertRaises(asyncio.CancelledError),
        ):
            await self.publisher.run()
        self.assertEqual(
            [record.levelname for record in logs.records], ["INFO", "WARNING", "INFO"]
        )
        self.assertIsNone(logs.records[1].exc_info)
        self.assertIn("восстановлено", logs.output[-1])

    async def test_contract(self) -> None:
        """Сверить ответы API и сообщения для обоих видов событий и рассылок.

        Каждый запрос должен дать одну публикацию с исходным UUID, типом
        заявки и обязательной маршрутизацией. Брокер подтверждает её приём.
        """
        cases: list[tuple[str, dict[str, object]]] = [
            ("events", EVENT),
            ("events", EVENT | {"operation": "film.created", "data": FILM}),
            ("mailings", MAILING),
            (
                "mailings",
                MAILING
                | {"recipients": {"type": "users", "user_ids": [USER]}, "data": FILM},
            ),
        ]
        for path, body in cases:
            with self.subTest(body=body):
                self.publish.reset_mock()
                response = await self.client.post(path, json=body)
                self.assertEqual(response.status_code, 202, response.text)
                self.assertEqual(
                    response.json(),
                    {"request_id": body["request_id"], "status": "accepted"},
                )
                self.publish.assert_awaited_once()
                message = self.publish.call_args.args[0]
                self.assertEqual(json.loads(message.body), body | {"type": path[:-1]})
                self.assertEqual(message.delivery_mode, DeliveryMode.PERSISTENT)
                self.assertEqual(message.message_id, body["request_id"])
                self.assertEqual(
                    self.publish.call_args.kwargs,
                    {"routing_key": QUEUE, "mandatory": True},
                )

    async def test_invalid_requests(self) -> None:
        """Проверить отказ при недопустимых данных на разных уровнях заявки.

        Ошибки в UUID, составе полей, получателях и каналах должны приводить
        к ответу 422 без единого обращения к обменнику.
        """
        events: list[dict[str, object]] = [
            {"operation": "unknown"},
            {"data": FILM},
            {"data": {}},
            {"request_id": "bad"},
            {"data": {"user_id": 1}},
            {"data": {"user_id": USER, "email": "private"}},
            {"operation": "film.created", "data": {"film_id": "bad"}},
        ]
        for change in events:
            with self.subTest(change=change):
                response = await self.client.post("events", json=EVENT | change)
                self.assertEqual(response.status_code, 422)
        mailings: list[dict[str, object]] = [
            {"template_version_id": "bad"},
            {"channels": []},
            {"channels": ["sms"]},
            {"channels": ["email", "email"]},
            {"type": "mailing"},
            {"data": {"film_id": None}},
            {"data": {"name": "private"}},
            {"recipients": {"type": "all", "user_ids": [USER]}},
            {"recipients": {"type": "users", "user_ids": []}},
            {"recipients": {"type": "users", "user_ids": ["bad"]}},
            {"recipients": {"type": "users", "user_ids": [USER, USER.upper()]}},
        ]
        for change in mailings:
            with self.subTest(change=change):
                response = await self.client.post("mailings", json=MAILING | change)
                self.assertEqual(response.status_code, 422)
        self.publish.assert_not_called()

    async def test_health_and_offline(self) -> None:
        """Проверить готовность до и после потери канала RabbitMQ.

        Без канала проверка готовности и отправка события должны вернуть
        503. Ни один из запросов не должен публиковать сообщение.
        """
        self.assertEqual((await self.client.get("health")).status_code, 200)
        self.publisher.channel = None
        self.assertEqual((await self.client.get("health")).status_code, 503)
        self.assertEqual(
            (await self.client.post("events", json=EVENT)).status_code, 503
        )
        self.publish.assert_not_called()

    async def test_confirmation_timeout(self) -> None:
        """Проверить ограничение времени ожидания подтверждения.

        Обменник не отвечает. Внутренний таймаут публикации должен привести
        к ответу 503 раньше, чем истечёт предельное время самого теста.
        """
        self.publisher.settings.publish_timeout = 0.02

        async def stalled(*args: object, **kwargs: object) -> None:
            """Имитировать публикацию без ответа от брокера.

            Принимает аргументы обменника и ждёт отмены по таймауту.
            """
            await asyncio.Event().wait()

        self.publish.side_effect = stalled
        async with asyncio.timeout(1):
            response = await self.client.post("events", json=EVENT)
        self.assertEqual(response.status_code, 503)

    async def test_no_ack(self) -> None:
        """Проверить обработку отказов при отправке рассылки.

        Отрицательное подтверждение, отсутствие ответа и сетевые ошибки
        должны приводить к одному и тому же коду 503.
        """
        self.publish.side_effect = [Basic.Nack(), None, TimeoutError, ConnectionError]
        for _ in range(4):
            response = await self.client.post("mailings", json=MAILING)
            self.assertEqual(response.status_code, 503)
