"""Проверки HTTP-контракта и маршрутизации событий по топикам."""

import asyncio
import json
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from jose import jwt
from rsa import newkeys

from api.routers.metrics import router
from core.config import settings
from core.publications import Publication, PublicationStoreABC
from core.publisher import EventPublisherABC, PublishError
from main import app


class RecordingPublisher(EventPublisherABC):
    """Публикатор для проверки переданных сообщений без Kafka."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.attempts = 0
        self.messages: list[tuple[str, bytes, bytes]] = []

    async def publish(self, topic: str, key: bytes, payload: bytes) -> None:
        """Сохранить сообщение или имитировать отказ брокера."""
        self.attempts += 1
        if self.fail:
            raise PublishError("Брокер недоступен")
        self.messages.append((topic, key, payload))


class WaitingPublisher(RecordingPublisher):
    """Остановить первую отправку, пока не придёт конкурентный запрос."""

    def __init__(self) -> None:
        super().__init__()
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def publish(self, topic: str, key: bytes, payload: bytes) -> None:
        self.started.set()
        await self.release.wait()
        await super().publish(topic, key, payload)


class MemoryPublicationStore(PublicationStoreABC):
    """Общий атомарный реестр для HTTP-проверок без Redis-сервера."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._states: dict[UUID, Publication] = {}
        self._owners: dict[UUID, str] = {}

    async def claim(self, event_id: UUID, fingerprint: str, owner: str) -> bool:
        async with self._lock:
            if event_id in self._states:
                return False
            self._states[event_id] = Publication("pending", fingerprint)
            self._owners[event_id] = owner
            return True

    async def get(self, event_id: UUID) -> Publication | None:
        return self._states.get(event_id)

    async def confirm(self, event_id: UUID, fingerprint: str, owner: str) -> bool:
        async with self._lock:
            if self._owners.get(event_id) != owner:
                return False
            self._states[event_id] = Publication("confirmed", fingerprint, event_id)
            return True

    async def mark_unknown(self, event_id: UUID, fingerprint: str, owner: str) -> None:
        async with self._lock:
            if self._owners.get(event_id) == owner:
                self._states[event_id] = Publication("unknown", fingerprint)


VISITOR_ID = uuid4()
SESSION_ID = uuid4()
FILM_ID = uuid4()


@pytest.fixture(scope="module")
def auth_tokens(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[dict[str, str]]:
    """Подписать действующий и просроченный JWT тестовым RSA-ключом."""
    public_key, private_key = newkeys(2048)
    public_key_path = tmp_path_factory.mktemp("metrics-jwt") / "public.pem"
    public_key_path.write_bytes(public_key.save_pkcs1())
    previous_path = settings.jwt_public_key_path
    settings.jwt_public_key_path = public_key_path
    claims = {
        "user_id": str(uuid4()),
        "session_id": str(SESSION_ID),
        "jti": str(uuid4()),
        "type": "access",
    }
    private_pem = private_key.save_pkcs1().decode()
    now = int(time.time())
    try:
        yield {
            "valid": jwt.encode(
                {**claims, "exp": now + 3600}, private_pem, algorithm="RS256"
            ),
            "expired": jwt.encode(
                {**claims, "exp": now - 3600}, private_pem, algorithm="RS256"
            ),
        }
    finally:
        settings.jwt_public_key_path = previous_path


@pytest.fixture
def auth_headers(auth_tokens: dict[str, str]) -> dict[str, str]:
    """Передать в HTTP-запросе действительный Bearer-токен."""
    return {"Authorization": f"Bearer {auth_tokens['valid']}"}


@pytest.fixture(autouse=True)
def publication_store() -> Iterator[MemoryPublicationStore]:
    """Изолировать записи публикаций между тестами."""
    store = MemoryPublicationStore()
    app.state.publications = store
    yield store


def make_api(publisher: EventPublisherABC, store: PublicationStoreABC) -> FastAPI:
    """Создать независимый экземпляр API с общим хранилищем."""
    api = FastAPI()
    api.include_router(router)
    api.state.publisher = publisher
    api.state.publications = store
    return api


@pytest.mark.parametrize(
    ("path", "event_type", "details"),
    [
        (
            "clicks",
            "click",
            {"element_type": "film", "element_id": str(FILM_ID), "page_path": "/films"},
        ),
        ("page-views", "page_view", {"page_path": "/films", "duration_ms": 4000}),
        (
            "quality-changes",
            "quality_change",
            {
                "film_id": str(FILM_ID),
                "previous_quality": "720p",
                "new_quality": "1080p",
                "position_ms": 1000,
            },
        ),
        (
            "video-completions",
            "video_complete",
            {"film_id": str(FILM_ID), "watch_duration_ms": 60000},
        ),
        (
            "search-filters",
            "search_filter",
            {"filters": {"genre_ids": [str(uuid4())], "rating_gte": 7}},
        ),
    ],
)
def test_event_is_published_to_its_topic(
    path: str,
    event_type: str,
    details: dict[str, object],
    auth_headers: dict[str, str],
) -> None:
    """Каждый endpoint отправляет валидный JSON в собственный топик."""
    publisher = RecordingPublisher()
    app.state.publisher = publisher
    body = {"visitor_id": str(VISITOR_ID), "session_id": str(SESSION_ID), **details}

    async def send_request() -> tuple[int, dict[str, object]]:
        """Отправить запрос через ASGI без запуска Kafka."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers,
        ) as client:
            response = await client.post(f"/api/v1/metrics/{path}", json=body)
            return response.status_code, response.json()

    status_code, response_body = asyncio.run(send_request())
    assert status_code == 202
    assert len(publisher.messages) == 1
    topic, key, payload = publisher.messages[0]
    event = json.loads(payload)
    assert topic == (
        "metrics.video_completed"
        if event_type == "video_complete"
        else f"metrics.{event_type}"
    )
    assert key == VISITOR_ID.bytes
    assert event["event_type"] == event_type
    assert event["visitor_id"] == str(VISITOR_ID)
    assert event["session_id"] == str(SESSION_ID)
    assert UUID(event["event_id"]) == UUID(response_body["event_id"])
    assert event["occurred_at"].endswith("Z")


def test_explicit_video_complete_is_published_and_understood_by_etl(
    auth_headers: dict[str, str],
) -> None:
    """Документированный тип события проходит API и схему ETL."""
    publisher = RecordingPublisher()
    app.state.publisher = publisher
    body = {
        "event_type": "video_complete",
        "visitor_id": str(VISITOR_ID),
        "session_id": str(SESSION_ID),
        "film_id": str(FILM_ID),
        "watch_duration_ms": 60000,
    }

    async def send_request() -> int:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers,
        ) as client:
            response = await client.post("/api/v1/metrics/video-completions", json=body)
            return response.status_code

    assert asyncio.run(send_request()) == 202
    topic, _, payload = publisher.messages[0]
    assert topic == "metrics.video_completed"
    assert json.loads(payload)["event_type"] == "video_complete"

    etl_src = Path(__file__).resolve().parents[2] / "metrics-etl" / "src"
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            """import json
import sys
from core.models import EventRecord
from services.transformer import MetricEventTransformer

record = EventRecord(sys.argv[1], 0, 0, sys.stdin.buffer.read())
row = MetricEventTransformer().transform(record)
print(json.dumps({"table": row.table.value, "row": row.data}))
""",
            topic,
        ],
        input=payload,
        capture_output=True,
        check=True,
        cwd=etl_src,
    )
    transformed = json.loads(result.stdout)
    assert transformed["table"] == "video_completions"
    assert transformed["row"]["film_id"] == str(FILM_ID)
    assert transformed["row"]["watch_duration_ms"] == 60000


@pytest.mark.parametrize(
    ("path", "details"),
    [
        ("page-views", {"page_path": "/films", "duration_ms": -1}),
        (
            "quality-changes",
            {
                "film_id": str(FILM_ID),
                "previous_quality": "720p",
                "new_quality": "720p",
                "position_ms": 0,
            },
        ),
        ("search-filters", {"filters": {}}),
        (
            "search-filters",
            {"filters": {"rating_gte": 8, "rating_lte": 5}},
        ),
    ],
)
def test_invalid_event_is_not_published(
    path: str, details: dict[str, object], auth_headers: dict[str, str]
) -> None:
    """Ошибочные данные возвращают 400 и не достигают публикатора."""
    publisher = RecordingPublisher()
    app.state.publisher = publisher
    body = {"visitor_id": str(VISITOR_ID), "session_id": str(SESSION_ID), **details}

    async def send_request() -> tuple[int, dict[str, str]]:
        """Получить ответ на невалидное событие."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers,
        ) as client:
            response = await client.post(f"/api/v1/metrics/{path}", json=body)
            return response.status_code, response.json()

    assert asyncio.run(send_request()) == (
        400,
        {"detail": "Событие не соответствует схеме"},
    )
    assert publisher.messages == []


def test_openapi_documents_schema_error_as_400() -> None:
    """Спецификация метрик описывает код ошибки схемы из требований."""
    schema = app.openapi()
    for path in (
        "clicks",
        "page-views",
        "quality-changes",
        "video-completions",
        "search-filters",
    ):
        responses = schema["paths"][f"/api/v1/metrics/{path}"]["post"]["responses"]
        assert responses["400"]["description"] == "Событие не соответствует схеме"
        assert responses["400"]["content"]["application/json"]["schema"] == {
            "$ref": "#/components/schemas/InvalidEventResponse"
        }
        assert "422" not in responses


@pytest.mark.parametrize("token_state", ["missing", "expired"])
def test_missing_or_expired_token_does_not_publish(
    token_state: str, auth_tokens: dict[str, str]
) -> None:
    """Без действующего токена API возвращает 401 до вызова публикатора."""
    publisher = RecordingPublisher()
    app.state.publisher = publisher
    headers = (
        {"Authorization": f"Bearer {auth_tokens['expired']}"}
        if token_state == "expired"
        else {}
    )

    async def send_request() -> int:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=headers,
        ) as client:
            response = await client.post(
                "/api/v1/metrics/clicks",
                json={
                    "visitor_id": str(VISITOR_ID),
                    "session_id": str(SESSION_ID),
                    "element_type": "film",
                    "element_id": str(FILM_ID),
                    "page_path": "/films",
                },
            )
            return response.status_code

    assert asyncio.run(send_request()) == 401
    assert publisher.attempts == 0
    assert publisher.messages == []


def test_broker_failure_returns_503(auth_headers: dict[str, str]) -> None:
    """API не подтверждает событие, когда брокер недоступен."""
    publisher = RecordingPublisher(fail=True)
    app.state.publisher = publisher

    async def send_request() -> tuple[int, str]:
        """Отправить корректное событие при отказе публикатора."""
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers,
        ) as client:
            response = await client.post(
                "/api/v1/metrics/clicks",
                json={
                    "visitor_id": str(VISITOR_ID),
                    "session_id": str(SESSION_ID),
                    "element_type": "film",
                    "element_id": str(FILM_ID),
                    "page_path": "/films",
                },
            )
            return response.status_code, response.json()["detail"]

    assert asyncio.run(send_request()) == (
        503,
        "Доставка события в Kafka не подтверждена",
    )
    assert publisher.attempts == 1


def test_concurrent_requests_publish_once(
    publication_store: MemoryPublicationStore,
    auth_headers: dict[str, str],
) -> None:
    """Два экземпляра API с одним Redis-реестром дают одну отправку."""
    first_publisher = WaitingPublisher()
    second_publisher = RecordingPublisher()
    first_api = make_api(first_publisher, publication_store)
    second_api = make_api(second_publisher, publication_store)
    event_id = uuid4()
    body = {
        "event_id": str(event_id),
        "visitor_id": str(VISITOR_ID),
        "session_id": str(SESSION_ID),
        "element_type": "film",
        "element_id": str(FILM_ID),
        "page_path": "/films",
    }

    async def send_requests() -> tuple[object, object]:
        async with (
            AsyncClient(
                transport=ASGITransport(app=first_api),
                base_url="http://one",
                headers=auth_headers,
            ) as first_client,
            AsyncClient(
                transport=ASGITransport(app=second_api),
                base_url="http://two",
                headers=auth_headers,
            ) as second_client,
        ):
            first = asyncio.create_task(
                first_client.post("/api/v1/metrics/clicks", json=body)
            )
            await asyncio.wait_for(first_publisher.started.wait(), 1)
            second = asyncio.create_task(
                second_client.post("/api/v1/metrics/clicks", json=body)
            )
            await asyncio.sleep(0.05)
            assert second_publisher.messages == []
            first_publisher.release.set()
            return await asyncio.gather(first, second)

    first_response, second_response = asyncio.run(send_requests())
    assert first_response.status_code == second_response.status_code == 202
    assert first_response.json() == second_response.json()
    assert first_response.json() == {"event_id": str(event_id)}
    assert len(first_publisher.messages) == 1
    assert second_publisher.messages == []


def test_retry_after_lost_response_returns_saved_confirmation(
    publication_store: MemoryPublicationStore,
    auth_headers: dict[str, str],
) -> None:
    """Повтор после потери HTTP-ответа не публикует событие снова."""
    first_publisher = RecordingPublisher()
    second_publisher = RecordingPublisher()
    first_api = make_api(first_publisher, publication_store)
    second_api = make_api(second_publisher, publication_store)
    event_id = uuid4()
    body = {
        "event_id": str(event_id),
        "visitor_id": str(VISITOR_ID),
        "session_id": str(SESSION_ID),
        "page_path": "/films",
        "duration_ms": 4000,
    }

    async def send_requests() -> tuple[object, object]:
        async with AsyncClient(
            transport=ASGITransport(app=first_api),
            base_url="http://one",
            headers=auth_headers,
        ) as first_client:
            lost_response = await first_client.post(
                "/api/v1/metrics/page-views", json=body
            )
        async with AsyncClient(
            transport=ASGITransport(app=second_api),
            base_url="http://two",
            headers=auth_headers,
        ) as second_client:
            retry = await second_client.post("/api/v1/metrics/page-views", json=body)
        return lost_response, retry

    lost_response, retry = asyncio.run(send_requests())
    assert lost_response.status_code == retry.status_code == 202
    assert lost_response.json() == retry.json() == {"event_id": str(event_id)}
    assert len(first_publisher.messages) == 1
    assert second_publisher.messages == []


def test_generated_event_id_can_be_used_for_later_retry(
    auth_headers: dict[str, str],
) -> None:
    """ID из ответа подходит для повтора запроса без исходного event_id."""
    publisher = RecordingPublisher()
    app.state.publisher = publisher
    body = {
        "visitor_id": str(VISITOR_ID),
        "session_id": str(SESSION_ID),
        "page_path": "/films",
        "duration_ms": 4000,
    }

    async def send_requests() -> tuple[object, object]:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers,
        ) as client:
            first = await client.post("/api/v1/metrics/page-views", json=body)
            retry = await client.post(
                "/api/v1/metrics/page-views",
                json={**body, "event_id": first.json()["event_id"]},
            )
        return first, retry

    first, retry = asyncio.run(send_requests())
    assert first.status_code == retry.status_code == 202
    assert first.json() == retry.json()
    assert len(publisher.messages) == 1


def test_same_event_id_with_different_payload_is_rejected(
    auth_headers: dict[str, str],
) -> None:
    """Коллизия event_id не скрывает изменение данных события."""
    publisher = RecordingPublisher()
    app.state.publisher = publisher
    event_id = uuid4()
    body = {
        "event_id": str(event_id),
        "visitor_id": str(VISITOR_ID),
        "session_id": str(SESSION_ID),
        "page_path": "/films",
        "duration_ms": 4000,
    }

    async def send_requests() -> tuple[int, int, str]:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers,
        ) as client:
            accepted = await client.post("/api/v1/metrics/page-views", json=body)
            changed = await client.post(
                "/api/v1/metrics/page-views",
                json={**body, "duration_ms": 5000},
            )
        return accepted.status_code, changed.status_code, changed.json()["detail"]

    assert asyncio.run(send_requests()) == (
        202,
        409,
        "event_id уже используется для другого события",
    )
    assert len(publisher.messages) == 1


def test_unknown_kafka_result_is_not_republished(
    auth_headers: dict[str, str],
) -> None:
    """После неоднозначной ошибки Kafka повтор не создаёт вторую отправку."""
    app.state.publisher = RecordingPublisher(fail=True)
    event_id = uuid4()
    body = {
        "event_id": str(event_id),
        "visitor_id": str(VISITOR_ID),
        "session_id": str(SESSION_ID),
        "page_path": "/films",
        "duration_ms": 4000,
    }

    async def send_requests() -> tuple[int, int, str, RecordingPublisher]:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
            headers=auth_headers,
        ) as client:
            first = await client.post("/api/v1/metrics/page-views", json=body)
            second_publisher = RecordingPublisher()
            app.state.publisher = second_publisher
            second = await client.post("/api/v1/metrics/page-views", json=body)
        return (
            first.status_code,
            second.status_code,
            second.json()["detail"],
            second_publisher,
        )

    first_status, second_status, detail, second_publisher = asyncio.run(send_requests())
    assert (first_status, second_status) == (503, 503)
    assert detail == "Статус доставки события неизвестен"
    assert second_publisher.messages == []
