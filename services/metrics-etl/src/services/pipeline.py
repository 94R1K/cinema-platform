"""Оркестрация чтения Kafka и загрузки в ClickHouse."""

import asyncio
import logging
from typing import Any

from core.contracts import EventSinkABC, EventSourceABC, EventTransformerABC, SinkError
from core.models import EventRecord, MetricTable

logger = logging.getLogger(__name__)


class MetricsETL:
    """Переносит пачки событий и подтверждает Kafka после загрузки."""

    def __init__(
        self,
        source: EventSourceABC,
        transformer: EventTransformerABC,
        sink: EventSinkABC,
        retry_delay_seconds: float,
    ) -> None:
        self._source = source
        self._transformer = transformer
        self._sink = sink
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
                            "ClickHouse insert failed; retrying the same batch"
                        )
                        await asyncio.sleep(self._retry_delay_seconds)
        finally:
            await self._source.stop()

    async def process_batch(self, records: list[EventRecord]) -> None:
        """Записать строки по таблицам и только затем подтвердить смещения."""
        grouped: dict[MetricTable, list[dict[str, Any]]] = {}
        for record in records:
            if row := self._transformer.transform(record):
                grouped.setdefault(row.table, []).append(row.data)

        for table, rows in grouped.items():
            await self._sink.write(table, rows)

        await self._source.commit()
        logger.info("Committed %d Kafka records", len(records))
