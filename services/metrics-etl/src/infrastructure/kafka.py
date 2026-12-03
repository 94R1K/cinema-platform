"""Чтение метрик и публикация неисправимых событий в Kafka."""

import asyncio
import base64
import json
from typing import Any

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.errors import KafkaError

from core.contracts import DeadLetterError, DeadLetterPublisherABC, EventSourceABC
from core.events import DEAD_LETTER_TOPIC
from core.models import EventRecord, MetricTable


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


class KafkaDeadLetterPublisher(DeadLetterPublisherABC):
    """Сохраняет строку и причину отказа до подтверждения смещений источника."""

    def __init__(self, producer: AIOKafkaProducer) -> None:
        self._producer = producer

    async def publish(
        self,
        record: EventRecord,
        table: MetricTable | None,
        row: dict[str, Any] | None,
        reason: str,
    ) -> None:
        message = {
            "source_topic": record.topic,
            "source_partition": record.partition,
            "source_offset": record.offset,
            "source_payload_base64": base64.b64encode(record.payload).decode("ascii"),
            "target_table": table.value if table is not None else None,
            "row": row,
            "reason": reason,
        }
        key = f"{record.topic}:{record.partition}:{record.offset}".encode()
        value = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode()
        try:
            async with asyncio.timeout(10):
                await self._producer.send_and_wait(
                    DEAD_LETTER_TOPIC, key=key, value=value
                )
        except (KafkaError, OSError, TimeoutError) as exc:
            raise DeadLetterError(
                "Kafka не подтвердила запись проблемного события"
            ) from exc
