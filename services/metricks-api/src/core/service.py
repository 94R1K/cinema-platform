"""Контракт сервиса сбора метрик."""

from abc import ABC, abstractmethod
from uuid import UUID

from core.events import MetricEvent


class MetricServiceABC(ABC):
    """Абстрактный сервис записи пользовательских событий."""

    @abstractmethod
    async def record(self, event: MetricEvent) -> UUID:
        """Записать событие и вернуть сохранённое подтверждение."""
