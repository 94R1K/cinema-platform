"""Контракт сервиса сбора метрик."""

from abc import ABC, abstractmethod

from core.events import MetricEvent


class MetricServiceABC(ABC):
    """Абстрактный сервис записи пользовательских событий."""

    @abstractmethod
    async def record(self, event: MetricEvent) -> None:
        """Записать событие в соответствующий топик."""
