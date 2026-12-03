"""Контракт сообщений, поступающих из пяти топиков метрик."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from core.models import MetricTable

DEAD_LETTER_TOPIC = "metrics.dead_letter"


class EventBase(BaseModel):
    """Общие поля сообщения без привязки к авторизованному пользователю."""

    model_config = ConfigDict(extra="ignore")

    event_id: UUID
    event_type: str
    visitor_id: UUID
    session_id: UUID
    occurred_at: AwareDatetime


class ClickEvent(EventBase):
    """Клик по элементу интерфейса."""

    event_type: Literal["click"]
    element_type: str
    element_id: str
    page_path: str


class PageViewEvent(EventBase):
    """Просмотр страницы."""

    event_type: Literal["page_view"]
    page_path: str
    duration_ms: int = Field(ge=0)


class QualityChangeEvent(EventBase):
    """Изменение качества видео."""

    event_type: Literal["quality_change"]
    film_id: UUID
    previous_quality: str
    new_quality: str
    position_ms: int = Field(ge=0)


class VideoCompletedEvent(EventBase):
    """Досмотр видео до конца."""

    event_type: Literal["video_complete", "video_completed"]
    film_id: UUID
    watch_duration_ms: int = Field(ge=0)


class SearchFilters(BaseModel):
    """Фильтры, использованные при поиске."""

    genre_ids: list[UUID] = Field(default_factory=list)
    person_ids: list[UUID] = Field(default_factory=list)
    rating_gte: float | None = None
    rating_lte: float | None = None


class SearchFilterEvent(EventBase):
    """Применение фильтров поиска."""

    event_type: Literal["search_filter"]
    filters: SearchFilters


TOPIC_MODELS: dict[str, tuple[type[EventBase], MetricTable]] = {
    "metrics.click": (ClickEvent, MetricTable.CLICKS),
    "metrics.page_view": (PageViewEvent, MetricTable.PAGE_VIEWS),
    "metrics.quality_change": (QualityChangeEvent, MetricTable.QUALITY_CHANGES),
    "metrics.video_completed": (VideoCompletedEvent, MetricTable.VIDEO_COMPLETIONS),
    "metrics.search_filter": (SearchFilterEvent, MetricTable.SEARCH_FILTERS),
}
