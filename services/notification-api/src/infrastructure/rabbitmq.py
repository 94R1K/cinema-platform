"""Публикация заявок с подтверждением RabbitMQ."""

import asyncio
import logging

import aio_pika
from aio_pika.abc import AbstractChannel, AbstractExchange
from aio_pika.exceptions import CONNECTION_EXCEPTIONS
from pamqp.commands import Basic

from core.config import Settings
from core.publisher import Unavailable


logger = logging.getLogger("uvicorn.error.broker")
QUEUE = "notifications.requests"
FAILED = "notifications.failed"


async def declare_topology(channel: AbstractChannel) -> AbstractExchange:
    """Подготовить очереди заявок и ошибок на открытом канале RabbitMQ.

    Объявляет сохраняемые обменники и очереди, затем связывает их по именам
    очередей. Если воркер отклонит сообщение без возврата, брокер направит
    его в очередь ошибок. Возвращает обменник для публикации новых заявок.
    """
    exchange = await channel.declare_exchange("notifications", durable=True)
    dlx = await channel.declare_exchange("notifications.dlx", durable=True)
    failed = await channel.declare_queue(FAILED, durable=True)
    await failed.bind(dlx, routing_key=FAILED)
    queue = await channel.declare_queue(
        QUEUE,
        durable=True,
        arguments={
            "x-dead-letter-exchange": dlx.name,
            "x-dead-letter-routing-key": FAILED,
        },
    )
    await queue.bind(exchange, routing_key=QUEUE)
    return exchange


class RabbitMQPublisher:
    """Управляет каналом RabbitMQ и публикацией сообщений.

    Один экземпляр обслуживает запросы приложения. Фоновая задача поддерживает
    соединение, а каждый запрос отдельно ожидает подтверждения своей публикации.
    """

    def __init__(self, settings: Settings):
        self.settings = settings
        self.channel: AbstractChannel | None = None
        self.exchange: AbstractExchange | None = None

    @property
    def ready(self) -> bool:
        """Показать, готов ли канал к публикации без пробной отправки.

        Канал становится доступен после настройки очередей. До этого момента
        и после закрытия канала проверка возвращает False.
        """
        return self.channel is not None and not self.channel.is_closed

    async def run(self) -> None:
        """Поддерживать подключение к брокеру до остановки приложения.

        Открывает канал с подтверждениями и обработкой возвратов, затем
        настраивает очереди. После закрытия канала или ошибки подключения
        сбрасывает состояние и через две секунды повторяет попытку.
        При сбое пишет одно предупреждение, после настройки очередей сообщает
        о восстановлении. Отмена задачи завершает цикл и закрывает соединение.
        """
        reconnecting = False
        while True:
            reason = "канал закрыт"
            try:
                async with await aio_pika.connect(
                    host=self.settings.rabbitmq_host,
                    port=self.settings.rabbitmq_port,
                    login=self.settings.rabbitmq_default_user,
                    password=self.settings.rabbitmq_default_pass.get_secret_value(),
                    timeout=5,
                ) as connection:
                    channel = await connection.channel(
                        publisher_confirms=True, on_return_raises=True
                    )
                    self.exchange = await declare_topology(channel)
                    self.channel = channel
                    if reconnecting:
                        logger.info("Соединение с RabbitMQ восстановлено")
                        reconnecting = False
                    else:
                        logger.info("Соединение с RabbitMQ установлено")
                    await asyncio.shield(channel.closed())
            except CONNECTION_EXCEPTIONS as exc:
                reason = type(exc).__name__
            finally:
                self.exchange = None
                self.channel = None
            if not reconnecting:
                logger.warning(
                    "RabbitMQ недоступен (%s). Повторяем подключение каждые 2 секунды",
                    reason,
                )
                reconnecting = True
            await asyncio.sleep(2)

    async def publish(self, message_id: str, body: bytes) -> None:
        """Опубликовать готовое JSON-сообщение с заданным идентификатором.

        Включает сохранение сообщения на диске и обязательную маршрутизацию.
        Если канал недоступен, сообщение вернулось без маршрута или брокер
        не подтвердил приём в срок, возбуждает Unavailable.
        """
        exchange = self.exchange
        if exchange is None or not self.ready:
            raise Unavailable
        message = aio_pika.Message(
            body=body,
            content_type="application/json",
            message_id=message_id,
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )
        try:
            async with asyncio.timeout(self.settings.publish_timeout):
                result = await exchange.publish(
                    message, routing_key=QUEUE, mandatory=True
                )
        except CONNECTION_EXCEPTIONS as exc:
            logger.warning(
                "Нет подтверждения для %s: %s", message_id, type(exc).__name__
            )
            raise Unavailable from exc
        if not isinstance(result, Basic.Ack):
            raise Unavailable
