"""HTTP-маршруты для пяти пользовательских метрик."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel

from api.dependencies import UserDependency, get_metric_service
from core.events import (
    ClickEvent,
    PageViewEvent,
    QualityChangeEvent,
    SearchFilterEvent,
    VideoCompletedEvent,
)
from core.service import MetricServiceABC

router = APIRouter(prefix="/api/v1/metrics", tags=["metrics"])
MetricServiceDependency = Annotated[MetricServiceABC, Depends(get_metric_service)]


class EventAccepted(BaseModel):
    """Подтверждение записи события в Kafka."""

    event_id: UUID


@router.post(
    "/clicks", response_model=EventAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def record_click(
    event: ClickEvent,
    service: MetricServiceDependency,
    user: UserDependency,
) -> EventAccepted:
    """Записать клик по элементу интерфейса."""
    await service.record(event)
    return EventAccepted(event_id=event.event_id)


@router.post(
    "/page-views", response_model=EventAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def record_page_view(
    event: PageViewEvent,
    service: MetricServiceDependency,
    user: UserDependency,
) -> EventAccepted:
    """Записать просмотр страницы и время пребывания."""
    await service.record(event)
    return EventAccepted(event_id=event.event_id)


@router.post(
    "/quality-changes",
    response_model=EventAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def record_quality_change(
    event: QualityChangeEvent,
    service: MetricServiceDependency,
    user: UserDependency,
) -> EventAccepted:
    """Записать смену качества видео."""
    await service.record(event)
    return EventAccepted(event_id=event.event_id)


@router.post(
    "/video-completions",
    response_model=EventAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def record_video_completion(
    event: VideoCompletedEvent,
    service: MetricServiceDependency,
    user: UserDependency,
) -> EventAccepted:
    """Записать завершение просмотра видео."""
    await service.record(event)
    return EventAccepted(event_id=event.event_id)


@router.post(
    "/search-filters",
    response_model=EventAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def record_search_filter(
    event: SearchFilterEvent,
    service: MetricServiceDependency,
    user: UserDependency,
) -> EventAccepted:
    """Записать применение фильтров поиска."""
    await service.record(event)
    return EventAccepted(event_id=event.event_id)


@router.get("/health")
async def health() -> dict[str, str]:
    """Подтвердить работу HTTP-приложения."""
    return {"status": "ok"}
