"""Оркестрация чтения Kafka и загрузки в ClickHouse."""

import asyncio
import logging

from core.contracts import (
    DeadLetterPublisherABC,
    EventSinkABC,
    EventSourceABC,
    EventTransformerABC,
    InvalidRowError,
    SinkError,
)
from core.events import DEAD_LETTER_TOPIC
from core.models import EventRecord, EventRow, MetricTable

logger = logging.getLogger(__name__)


class MetricsETL:
    """Переносит пачки событий и подтверждает Kafka после загрузки."""

    def __init__(
        self,
        source: EventSourceABC,
        transformer: EventTransformerABC,
        sink: EventSinkABC,
        dead_letters: DeadLetterPublisherABC,
        retry_delay_seconds: float,
    ) -> None:
        self._source = source
        self._transformer = transformer
        self._sink = sink
        self._dead_letters = dead_letters
        self._retry_delay_seconds = retry_delay_seconds

    async def run(self) -> None:
        """Непрерывно обрабатывать пачки, повторяя загрузку после сбоя."""
        try:
            await self._source.start()
            while True:
                records = await self._source.read_batch()
                if not records:
                    continue
                while True:
                    try:
                        await self.process_batch(records)
                        break
                    except SinkError:
                        logger.exception(
                            "Временный сбой загрузки метрик; повторяем пачку"
                        )
                        await asyncio.sleep(self._retry_delay_seconds)
        finally:
            await self._source.stop()

    async def process_batch(self, records: list[EventRecord]) -> None:
        """Записать строки по таблицам и только затем подтвердить смещения."""
        grouped: dict[MetricTable, list[tuple[EventRecord, EventRow]]] = {}
        for record in records:
            if row := self._transformer.transform(record):
                grouped.setdefault(row.table, []).append((record, row))

        for table, entries in grouped.items():
            await self._write_or_quarantine(table, entries)

        await self._source.commit()
        logger.info("Подтверждено %d сообщений Kafka", len(records))

    async def _write_or_quarantine(
        self, table: MetricTable, entries: list[tuple[EventRecord, EventRow]]
    ) -> None:
        """Разделять отвергнутую пачку, пока не найдена проблемная строка."""
        try:
            await self._sink.write(table, [row.data for _, row in entries])
        except InvalidRowError as exc:
            if len(entries) == 1:
                record, row = entries[0]
                await self._dead_letters.publish(record, table, row.data, str(exc))
                logger.warning(
                    "Событие %s[%d] со смещением %d отправлено в %s: %s",
                    record.topic,
                    record.partition,
                    record.offset,
                    DEAD_LETTER_TOPIC,
                    exc,
                )
                return
            middle = len(entries) // 2
            await self._write_or_quarantine(table, entries[:middle])
            await self._write_or_quarantine(table, entries[middle:])
