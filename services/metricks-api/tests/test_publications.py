"""Проверки состояния и срока хранения публикаций в Redis-адаптере."""

import asyncio
from uuid import uuid4

from infrastructure.publications import PUBLICATION_TTL_SECONDS, RedisPublicationStore


class RedisDouble:
    """Минимальные Redis-команды для проверки сериализации и срока жизни."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.expirations: dict[str, int] = {}

    async def set(self, key: str, value: str, *, ex: int, nx: bool) -> bool:
        if nx and key in self.values:
            return False
        self.values[key] = value
        self.expirations[key] = ex
        return True

    async def get(self, key: str) -> str | None:
        return self.values.get(key)

    async def eval(
        self,
        script: str,
        key_count: int,
        key: str,
        expected: str,
        updated: str,
        expiration: int,
    ) -> int:
        assert key_count == 1
        assert "redis.call('GET'" in script
        if self.values.get(key) != expected:
            return 0
        self.values[key] = updated
        self.expirations[key] = expiration
        return 1


def test_redis_claim_and_confirmation_keep_receipt_for_24_hours() -> None:
    """Первый владелец подтверждает ID; другой не может заменить его ответ."""
    redis = RedisDouble()
    store = RedisPublicationStore(redis)
    event_id = uuid4()

    async def exercise() -> None:
        assert await store.claim(event_id, "first-payload", "first-owner")
        assert not await store.claim(event_id, "second-payload", "second-owner")
        assert not await store.confirm(event_id, "first-payload", "second-owner")
        assert await store.confirm(event_id, "first-payload", "first-owner")
        receipt = await store.get(event_id)
        assert receipt is not None
        assert receipt.status == "confirmed"
        assert receipt.fingerprint == "first-payload"
        assert receipt.event_id == event_id
        assert set(redis.expirations.values()) == {PUBLICATION_TTL_SECONDS}

    asyncio.run(exercise())
    assert PUBLICATION_TTL_SECONDS == 86_400
