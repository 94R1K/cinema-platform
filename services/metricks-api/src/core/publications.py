"""Состояние публикации события, общее для всех экземпляров API."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal
from uuid import UUID


class PublicationConflict(Exception):
    """Идентификатор уже использован для другого события."""


class PublicationUnavailable(Exception):
    """Нельзя безопасно подтвердить или повторить публикацию."""


PublicationStatus = Literal["pending", "confirmed", "unknown"]


@dataclass(frozen=True)
class Publication:
    status: PublicationStatus
    fingerprint: str
    event_id: UUID | None = None


class PublicationStoreABC(ABC):
    """Атомарный реестр публикаций по идентификатору события."""

    @abstractmethod
    async def claim(self, event_id: UUID, fingerprint: str, owner: str) -> bool:
        """Закрепить новый идентификатор за одной отправкой."""

    @abstractmethod
    async def get(self, event_id: UUID) -> Publication | None:
        """Прочитать текущее состояние публикации."""

    @abstractmethod
    async def confirm(self, event_id: UUID, fingerprint: str, owner: str) -> bool:
        """Сохранить подтверждение только для владельца отправки."""

    @abstractmethod
    async def mark_unknown(self, event_id: UUID, fingerprint: str, owner: str) -> None:
        """Запретить автоматическую повторную отправку при неопределённом исходе."""
