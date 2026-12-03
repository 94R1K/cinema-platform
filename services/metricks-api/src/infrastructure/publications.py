"""Атомарный реестр публикаций метрик в Redis."""

import json
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError

from core.publications import Publication, PublicationStoreABC, PublicationUnavailable

PUBLICATION_TTL_SECONDS = 24 * 60 * 60
KEY_PREFIX = "metrics:publication:"

COMPARE_AND_SET = """
if redis.call('GET', KEYS[1]) ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'EX', ARGV[3])
return 1
"""


def _encode(status: str, fingerprint: str, **fields: str) -> str:
    return json.dumps(
        {"status": status, "fingerprint": fingerprint, **fields},
        sort_keys=True,
        separators=(",", ":"),
    )


class RedisPublicationStore(PublicationStoreABC):
    """Хранит подтверждения 24 часа после ответа Kafka."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    @staticmethod
    def _key(event_id: UUID) -> str:
        return f"{KEY_PREFIX}{event_id}"

    async def claim(self, event_id: UUID, fingerprint: str, owner: str) -> bool:
        try:
            return bool(
                await self._redis.set(
                    self._key(event_id),
                    _encode("pending", fingerprint, owner=owner),
                    ex=PUBLICATION_TTL_SECONDS,
                    nx=True,
                )
            )
        except RedisError as exc:
            raise PublicationUnavailable(
                "Не удалось закрепить event_id в Redis"
            ) from exc

    async def get(self, event_id: UUID) -> Publication | None:
        try:
            raw = await self._redis.get(self._key(event_id))
        except RedisError as exc:
            raise PublicationUnavailable(
                "Не удалось прочитать состояние публикации из Redis"
            ) from exc
        if raw is None:
            return None
        try:
            data = json.loads(raw)
            status = data["status"]
            if status not in ("pending", "confirmed", "unknown"):
                raise ValueError("Некорректный статус публикации")
            return Publication(
                status=status,
                fingerprint=data["fingerprint"],
                event_id=UUID(data["event_id"]) if status == "confirmed" else None,
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise PublicationUnavailable(
                "Некорректное состояние публикации в Redis"
            ) from exc

    async def _replace(self, event_id: UUID, expected: str, updated: str) -> bool:
        try:
            return bool(
                await self._redis.eval(
                    COMPARE_AND_SET,
                    1,
                    self._key(event_id),
                    expected,
                    updated,
                    PUBLICATION_TTL_SECONDS,
                )
            )
        except RedisError as exc:
            raise PublicationUnavailable(
                "Не удалось обновить состояние публикации в Redis"
            ) from exc

    async def confirm(self, event_id: UUID, fingerprint: str, owner: str) -> bool:
        return await self._replace(
            event_id,
            _encode("pending", fingerprint, owner=owner),
            _encode("confirmed", fingerprint, event_id=str(event_id)),
        )

    async def mark_unknown(self, event_id: UUID, fingerprint: str, owner: str) -> None:
        await self._replace(
            event_id,
            _encode("pending", fingerprint, owner=owner),
            _encode("unknown", fingerprint),
        )
