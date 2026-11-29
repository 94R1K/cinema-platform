"""Проверки HTTP-контракта и маршрутизации событий по топикам."""

import asyncio
import json
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from core.publisher import EventPublisherABC, PublishError
from main import app


class RecordingPublisher(EventPublisherABC):
    """Публикатор для проверки переданных сообщений без Kafka."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.messages: list[tuple[str, bytes, bytes]] = []

    async def publish(self, topic: str, key: bytes, payload: bytes) -> None:
        """Сохранить сообщение или имитировать отказ брокера."""
        if self.fail:
            raise PublishError("broker unavailable")
        self.messages.append((topic, key, payload))


VISITOR_ID = uuid4()
SESSION_ID = uuid4()
FILM_ID = uuid4()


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
            "video_completed",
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
    path: str, event_type: str, details: dict[str, object]
) -> None:
    """Каждый endpoint отправляет валидный JSON в собственный топик."""
    publisher = RecordingPublisher()
    app.state.publisher = publisher
    body = {"visitor_id": str(VISITOR_ID), "session_id": str(SESSION_ID), **details}

    async def send_request() -> tuple[int, dict[str, object]]:
        """Отправить запрос через ASGI без запуска Kafka."""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(f"/api/v1/metrics/{path}", json=body)
            return response.status_code, response.json()

    status_code, response_body = asyncio.run(send_request())
    assert status_code == 202
    assert len(publisher.messages) == 1
    topic, key, payload = publisher.messages[0]
    event = json.loads(payload)
    assert topic == f"metrics.{event_type}"
    assert key == VISITOR_ID.bytes
    assert event["event_type"] == event_type
    assert event["visitor_id"] == str(VISITOR_ID)
    assert event["session_id"] == str(SESSION_ID)
    assert UUID(event["event_id"]) == UUID(response_body["event_id"])
    assert event["occurred_at"].endswith("Z")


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
def test_invalid_event_is_not_published(path: str, details: dict[str, object]) -> None:
    """Ошибочные данные возвращают 422 и не достигают публикатора."""
    publisher = RecordingPublisher()
    app.state.publisher = publisher
    body = {"visitor_id": str(VISITOR_ID), "session_id": str(SESSION_ID), **details}

    async def send_request() -> int:
        """Получить код ответа на невалидное событие."""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(f"/api/v1/metrics/{path}", json=body)
            return response.status_code

    assert asyncio.run(send_request()) == 422
    assert publisher.messages == []


def test_broker_failure_returns_503() -> None:
    """API не подтверждает событие, когда брокер недоступен."""
    app.state.publisher = RecordingPublisher(fail=True)

    async def send_request() -> int:
        """Отправить корректное событие при отказе публикатора."""
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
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

    assert asyncio.run(send_request()) == 503
