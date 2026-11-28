"""Прикладная логика записи пользовательских событий."""

from core.events import TOPICS, MetricEvent
from core.publisher import EventPublisherABC
from core.service import MetricServiceABC


class MetricService(MetricServiceABC):
    """Сериализует событие и выбирает топик по виду метрики."""

    def __init__(self, publisher: EventPublisherABC) -> None:
        self._publisher = publisher

    async def record(self, event: MetricEvent) -> None:
        """Отправить событие в Kafka, используя посетителя как ключ."""
        await self._publisher.publish(
            topic=TOPICS[event.event_type],
            key=event.visitor_id.bytes,
            payload=event.model_dump_json().encode("utf-8"),
        )
