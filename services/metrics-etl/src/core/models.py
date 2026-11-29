"""Модели данных между слоями ETL."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class MetricTable(StrEnum):
    """Таблицы ClickHouse для пользовательских событий."""

    CLICKS = "clicks"
    PAGE_VIEWS = "page_views"
    QUALITY_CHANGES = "quality_changes"
    VIDEO_COMPLETIONS = "video_completions"
    SEARCH_FILTERS = "search_filters"


@dataclass(frozen=True, slots=True)
class EventRecord:
    """Сообщение Kafka вместе с координатами для диагностики."""

    topic: str
    partition: int
    offset: int
    payload: bytes


@dataclass(frozen=True, slots=True)
class EventRow:
    """Подготовленная строка одной таблицы ClickHouse."""

    table: MetricTable
    data: dict[str, Any]
