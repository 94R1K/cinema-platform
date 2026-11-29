"""Схемы событий и соответствие событий топикам Kafka."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class EventType(StrEnum):
    """Поддерживаемые виды пользовательских действий."""

    CLICK = "click"
    PAGE_VIEW = "page_view"
    QUALITY_CHANGE = "quality_change"
    VIDEO_COMPLETED = "video_completed"
    SEARCH_FILTER = "search_filter"


TOPICS: dict[EventType, str] = {
    EventType.CLICK: "metrics.click",
    EventType.PAGE_VIEW: "metrics.page_view",
    EventType.QUALITY_CHANGE: "metrics.quality_change",
    EventType.VIDEO_COMPLETED: "metrics.video_completed",
    EventType.SEARCH_FILTER: "metrics.search_filter",
}


class EventBase(BaseModel):
    """Общие сведения о событии и анонимном посетителе."""

    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    visitor_id: UUID
    session_id: UUID
    occurred_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))


class ClickEvent(EventBase):
    """Клик по элементу интерфейса."""

    event_type: Literal[EventType.CLICK] = EventType.CLICK
    element_type: Literal["film", "trailer", "category", "other"]
    element_id: str = Field(min_length=1, max_length=200)
    page_path: str = Field(min_length=1, max_length=2048)


class PageViewEvent(EventBase):
    """Просмотр страницы с длительностью пребывания на ней."""

    event_type: Literal[EventType.PAGE_VIEW] = EventType.PAGE_VIEW
    page_path: str = Field(min_length=1, max_length=2048)
    duration_ms: int = Field(ge=0)


class QualityChangeEvent(EventBase):
    """Смена качества воспроизведения видео."""

    event_type: Literal[EventType.QUALITY_CHANGE] = EventType.QUALITY_CHANGE
    film_id: UUID
    previous_quality: str = Field(min_length=1, max_length=20)
    new_quality: str = Field(min_length=1, max_length=20)
    position_ms: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_quality_changed(self) -> QualityChangeEvent:
        """Отклонить событие, в котором качество фактически не изменилось."""
        if self.previous_quality == self.new_quality:
            raise ValueError("new_quality must differ from previous_quality")
        return self


class VideoCompletedEvent(EventBase):
    """Досмотр фильма или эпизода до конца."""

    event_type: Literal[EventType.VIDEO_COMPLETED] = EventType.VIDEO_COMPLETED
    film_id: UUID
    watch_duration_ms: int = Field(ge=0)


class SearchFilters(BaseModel):
    """Фильтры, применённые при поиске контента."""

    model_config = ConfigDict(extra="forbid")

    genre_ids: list[UUID] = Field(default_factory=list, max_length=50)
    person_ids: list[UUID] = Field(default_factory=list, max_length=50)
    rating_gte: float | None = Field(default=None, ge=0, le=10)
    rating_lte: float | None = Field(default=None, ge=0, le=10)

    @model_validator(mode="after")
    def validate_filters(self) -> SearchFilters:
        """Проверить, что применён хотя бы один корректный фильтр."""
        if not (
            self.genre_ids
            or self.person_ids
            or self.rating_gte is not None
            or self.rating_lte is not None
        ):
            raise ValueError("at least one search filter is required")
        if (
            self.rating_gte is not None
            and self.rating_lte is not None
            and self.rating_gte > self.rating_lte
        ):
            raise ValueError("rating_gte must not exceed rating_lte")
        return self


class SearchFilterEvent(EventBase):
    """Применение фильтров поиска."""

    event_type: Literal[EventType.SEARCH_FILTER] = EventType.SEARCH_FILTER
    filters: SearchFilters


MetricEvent = (
    ClickEvent
    | PageViewEvent
    | QualityChangeEvent
    | VideoCompletedEvent
    | SearchFilterEvent
)
