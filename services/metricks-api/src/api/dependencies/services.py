"""Композиция зависимостей HTTP-слоя."""

from typing import Annotated

from fastapi import Depends, Request

from core.publications import PublicationStoreABC
from core.publisher import EventPublisherABC
from core.service import MetricServiceABC
from services.metrics import MetricService


async def get_publisher(request: Request) -> EventPublisherABC:
    """Получить общий публикатор из состояния приложения."""
    return request.app.state.publisher


async def get_publications(request: Request) -> PublicationStoreABC:
    """Получить общий для экземпляров API реестр публикаций."""
    return request.app.state.publications


async def get_metric_service(
    publisher: Annotated[EventPublisherABC, Depends(get_publisher)],
    publications: Annotated[PublicationStoreABC, Depends(get_publications)],
) -> MetricServiceABC:
    """Создать сервис метрик с внедрённым публикатором."""
    return MetricService(publisher, publications)
