"""Прикладная логика записи пользовательских событий."""

import asyncio
import hashlib
import json
from uuid import UUID, uuid4

from core.events import TOPICS, MetricEvent
from core.publications import (
    PublicationConflict,
    PublicationStoreABC,
    PublicationUnavailable,
)
from core.publisher import EventPublisherABC
from core.service import MetricServiceABC

CONFIRM_WAIT_SECONDS = 12


class MetricService(MetricServiceABC):
    """Публикует событие один раз за время жизни его записи в Redis."""

    def __init__(
        self, publisher: EventPublisherABC, publications: PublicationStoreABC
    ) -> None:
        self._publisher = publisher
        self._publications = publications

    async def record(self, event: MetricEvent) -> UUID:
        """Вернуть прежний ответ для повторного запроса с тем же событием."""
        topic = TOPICS[event.event_type]
        request = {
            "topic": topic,
            "event": event.model_dump(
                mode="json",
                exclude_unset=True,
                exclude={"event_id", "event_type"},
            ),
        }
        fingerprint = hashlib.sha256(
            json.dumps(request, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        owner = uuid4().hex

        if not await self._publications.claim(event.event_id, fingerprint, owner):
            return await self._wait_for_confirmation(event.event_id, fingerprint)

        try:
            await self._publisher.publish(
                topic=topic,
                key=event.visitor_id.bytes,
                payload=event.model_dump_json().encode("utf-8"),
            )
        except Exception, asyncio.CancelledError:
            # После ошибки отправки неизвестно, успела ли Kafka принять событие.
            await asyncio.shield(
                self._publications.mark_unknown(event.event_id, fingerprint, owner)
            )
            raise

        if not await asyncio.shield(
            self._publications.confirm(event.event_id, fingerprint, owner)
        ):
            raise PublicationUnavailable(
                "Срок закрепления event_id истёк до сохранения подтверждения"
            )
        return event.event_id

    async def _wait_for_confirmation(self, event_id: UUID, fingerprint: str) -> UUID:
        deadline = asyncio.get_running_loop().time() + CONFIRM_WAIT_SECONDS
        delay = 0.05
        while True:
            state = await self._publications.get(event_id)
            if state is None:
                raise PublicationUnavailable("Состояние публикации не найдено")
            if state.fingerprint != fingerprint:
                raise PublicationConflict(
                    "event_id уже используется для другого события"
                )
            if state.status == "confirmed":
                if state.event_id is None:
                    raise PublicationUnavailable("Подтверждение публикации отсутствует")
                return state.event_id
            if state.status == "unknown":
                raise PublicationUnavailable("Результат отправки в Kafka неизвестен")
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                raise PublicationUnavailable("Публикация ещё выполняется")
            await asyncio.sleep(min(delay, remaining))
            delay = min(delay * 2, 0.5)
