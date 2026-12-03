"""Адаптер публикации событий в Kafka."""

import asyncio

from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError

from core.publisher import EventPublisherABC, PublishError


class KafkaEventPublisher(EventPublisherABC):
    """Публикатор, ожидающий подтверждения от Kafka."""

    def __init__(self, producer: AIOKafkaProducer) -> None:
        self._producer = producer

    async def publish(self, topic: str, key: bytes, payload: bytes) -> None:
        """Передать JSON-сообщение в топик и дождаться подтверждения."""
        try:
            async with asyncio.timeout(10):
                await self._producer.send_and_wait(topic, key=key, value=payload)
        except (KafkaError, OSError, TimeoutError) as exc:
            raise PublishError("Kafka не подтвердила запись события") from exc
