"""Абстракции источника, преобразования и загрузки событий."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import Any

from core.models import EventRecord, EventRow, MetricTable


class SinkError(Exception):
    """Временный сбой загрузки, после которого можно повторить попытку."""


class InvalidRowError(Exception):
    """ClickHouse отклонил содержимое одной или нескольких строк."""


class FatalSinkError(Exception):
    """Ошибка конфигурации ClickHouse, которую не исправит повтор пачки."""


class DeadLetterError(SinkError):
    """Kafka не подтвердила запись проблемного события."""


class EventSourceABC(ABC):
    """Источник событий с ручным подтверждением обработанных смещений."""

    @abstractmethod
    async def start(self) -> None:
        """Подключиться к источнику событий."""

    @abstractmethod
    async def stop(self) -> None:
        """Закрыть подключение к источнику событий."""

    @abstractmethod
    async def read_batch(self) -> list[EventRecord]:
        """Прочитать ограниченную по размеру пачку событий."""

    @abstractmethod
    async def commit(self) -> None:
        """Подтвердить смещения после успешной загрузки."""


class EventTransformerABC(ABC):
    """Преобразователь сообщений брокера в строки хранилища."""

    @abstractmethod
    def transform(self, record: EventRecord) -> EventRow | None:
        """Вернуть строку для валидного события или пропустить неверное."""


class EventSinkABC(ABC):
    """Хранилище аналитических событий."""

    @abstractmethod
    async def write(self, table: MetricTable, rows: Sequence[dict[str, Any]]) -> None:
        """Загрузить пачку строк в таблицу и дождаться подтверждения."""


class DeadLetterPublisherABC(ABC):
    """Публикация неисправимых событий в отдельный топик Kafka."""

    @abstractmethod
    async def publish(
        self,
        record: EventRecord,
        table: MetricTable,
        row: dict[str, Any],
        reason: str,
    ) -> None:
        """Дождаться подтверждения записи с причиной отказа."""
