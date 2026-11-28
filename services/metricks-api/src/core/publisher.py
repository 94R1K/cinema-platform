"""Контракт публикации событий в брокер."""

from abc import ABC, abstractmethod


class PublishError(Exception):
    """Не удалось подтвердить запись события в брокер."""


class EventPublisherABC(ABC):
    """Абстрактный публикатор событий."""

    @abstractmethod
    async def publish(self, topic: str, key: bytes, payload: bytes) -> None:
        """Опубликовать событие и дождаться подтверждения брокера."""
