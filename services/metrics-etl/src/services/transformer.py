"""Преобразование сообщений Kafka в строки ClickHouse."""

from datetime import UTC

from pydantic import ValidationError

from core.contracts import EventTransformerABC, InvalidEventError
from core.events import TOPIC_MODELS, SearchFilterEvent
from core.models import EventRecord, EventRow


class MetricEventTransformer(EventTransformerABC):
    """Проверяет тип события и раскладывает фильтры по колонкам."""

    def transform(self, record: EventRecord) -> EventRow:
        """Преобразовать валидное событие, не записывая его содержимое в лог."""
        specification = TOPIC_MODELS.get(record.topic)
        if specification is None:
            raise InvalidEventError(f"Неизвестный топик события: {record.topic}")

        model, table = specification
        try:
            event = model.model_validate_json(record.payload)
        except ValidationError as exc:
            details = "; ".join(
                f"{'.'.join(map(str, error['loc'])) or 'сообщение'} ({error['type']})"
                for error in exc.errors(include_input=False, include_url=False)
            )
            raise InvalidEventError(
                f"Событие не прошло проверку схемы: {details}", table
            ) from exc

        row = event.model_dump(mode="json", exclude={"event_type", "filters"})
        row["occurred_at"] = event.occurred_at.astimezone(UTC).strftime(
            "%Y-%m-%d %H:%M:%S.%f"
        )[:-3]
        if isinstance(event, SearchFilterEvent):
            row.update(event.filters.model_dump(mode="json"))

        return EventRow(table=table, data=row)
