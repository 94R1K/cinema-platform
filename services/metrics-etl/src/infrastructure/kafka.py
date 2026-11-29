"""Чтение пяти топиков Kafka с ручным подтверждением смещений."""

from aiokafka import AIOKafkaConsumer

from core.contracts import EventSourceABC
from core.models import EventRecord


class KafkaEventSource(EventSourceABC):
    """Адаптер Kafka, ограничивающий размер считываемой пачки."""

    def __init__(
        self,
        consumer: AIOKafkaConsumer,
        batch_size: int,
        poll_timeout_ms: int,
    ) -> None:
        self._consumer = consumer
        self._batch_size = batch_size
        self._poll_timeout_ms = poll_timeout_ms

    async def start(self) -> None:
        """Подключить consumer к группе."""
        await self._consumer.start()

    async def stop(self) -> None:
        """Закрыть consumer и освободить его партиции."""
        await self._consumer.stop()

    async def read_batch(self) -> list[EventRecord]:
        """Прочитать пачку, сохранив координаты сообщений."""
        batches = await self._consumer.getmany(
            timeout_ms=self._poll_timeout_ms,
            max_records=self._batch_size,
        )
        return [
            EventRecord(
                topic=message.topic,
                partition=message.partition,
                offset=message.offset,
                payload=message.value,
            )
            for messages in batches.values()
            for message in messages
        ]

    async def commit(self) -> None:
        """Подтвердить текущие позиции всех прочитанных партиций."""
        await self._consumer.commit()
