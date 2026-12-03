"""Проверки публикации проблемной строки в отдельный топик Kafka."""

import asyncio
import base64
import json

import pytest

from core.contracts import DeadLetterError
from core.events import DEAD_LETTER_TOPIC
from core.models import EventRecord, MetricTable
from infrastructure.kafka import KafkaDeadLetterPublisher


class FakeProducer:
    """Сохраняет сообщение или имитирует сбой при подтверждении Kafka."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.sent: list[tuple[str, bytes, bytes]] = []

    async def send_and_wait(self, topic: str, *, key: bytes, value: bytes) -> None:
        if self.fail:
            raise OSError("Брокер недоступен")
        self.sent.append((topic, key, value))


def test_dead_letter_contains_source_row_and_reason() -> None:
    """Проблемную строку можно найти и восстановить по координатам Kafka."""
    producer = FakeProducer()
    record = EventRecord("metrics.click", 2, 42, b'{"event_id":"test"}')
    row = {"event_id": "test", "element_id": "bad"}

    asyncio.run(
        KafkaDeadLetterPublisher(producer).publish(
            record, MetricTable.CLICKS, row, "Некорректное значение"
        )
    )

    assert len(producer.sent) == 1
    topic, key, payload = producer.sent[0]
    assert topic == DEAD_LETTER_TOPIC
    assert key == b"metrics.click:2:42"
    message = json.loads(payload)
    assert message["source_topic"] == record.topic
    assert message["source_partition"] == record.partition
    assert message["source_offset"] == record.offset
    assert base64.b64decode(message["source_payload_base64"]) == record.payload
    assert message["target_table"] == MetricTable.CLICKS.value
    assert message["row"] == row
    assert message["reason"] == "Некорректное значение"


def test_dead_letter_requires_broker_confirmation() -> None:
    """Ошибка отправки не должна считаться сохранением проблемной строки."""
    record = EventRecord("metrics.click", 0, 1, b"{}")
    with pytest.raises(DeadLetterError):
        asyncio.run(
            KafkaDeadLetterPublisher(FakeProducer(fail=True)).publish(
                record, MetricTable.CLICKS, {}, "Некорректное значение"
            )
        )


def test_schema_error_preserves_original_message() -> None:
    """Исходные байты события и причина ошибки доступны для разбора."""
    producer = FakeProducer()
    record = EventRecord("metrics.click", 2, 43, b"{\xff")
    reason = "Событие не прошло проверку схемы: сообщение (json_invalid)"

    asyncio.run(KafkaDeadLetterPublisher(producer).publish(record, None, None, reason))

    topic, key, payload = producer.sent[0]
    message = json.loads(payload)
    assert topic == DEAD_LETTER_TOPIC
    assert key == b"metrics.click:2:43"
    assert message["source_topic"] == record.topic
    assert message["source_partition"] == record.partition
    assert message["source_offset"] == record.offset
    assert base64.b64decode(message["source_payload_base64"]) == record.payload
    assert message["target_table"] is None
    assert message["row"] is None
    assert message["reason"] == reason
