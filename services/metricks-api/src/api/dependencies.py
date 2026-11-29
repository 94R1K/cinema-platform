"""Композиция зависимостей HTTP-слоя."""

from typing import Annotated

from fastapi import Depends, Request

from core.publisher import EventPublisherABC
from core.service import MetricServiceABC
from services.metrics import MetricService


async def get_publisher(request: Request) -> EventPublisherABC:
    """Получить общий публикатор из состояния приложения."""
    return request.app.state.publisher


async def get_metric_service(
    publisher: Annotated[EventPublisherABC, Depends(get_publisher)],
) -> MetricServiceABC:
    """Создать сервис метрик с внедрённым публикатором."""
    return MetricService(publisher)
