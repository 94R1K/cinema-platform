"""Преобразование сообщений Kafka в строки ClickHouse."""

import logging
from datetime import UTC

from pydantic import ValidationError

from core.contracts import EventTransformerABC
from core.events import TOPIC_MODELS, SearchFilterEvent
from core.models import EventRecord, EventRow

logger = logging.getLogger(__name__)


class MetricEventTransformer(EventTransformerABC):
    """Проверяет тип события и раскладывает фильтры по колонкам."""

    def transform(self, record: EventRecord) -> EventRow | None:
        """Преобразовать валидное событие, не записывая его содержимое в лог."""
        specification = TOPIC_MODELS.get(record.topic)
        if specification is None:
            logger.warning("Unknown topic: %s", record.topic)
            return None

        model, table = specification
        try:
            event = model.model_validate_json(record.payload)
        except ValidationError as exc:
            logger.warning(
                "Invalid event at %s[%d] offset %d: %s",
                record.topic,
                record.partition,
                record.offset,
                exc.errors(include_input=False),
            )
            return None

        row = event.model_dump(mode="json", exclude={"event_type", "filters"})
        row["occurred_at"] = event.occurred_at.astimezone(UTC).strftime(
            "%Y-%m-%d %H:%M:%S.%f"
        )[:-3]
        if isinstance(event, SearchFilterEvent):
            row.update(event.filters.model_dump(mode="json"))

        return EventRow(table=table, data=row)
