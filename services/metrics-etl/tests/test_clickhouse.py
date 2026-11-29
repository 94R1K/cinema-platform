"""Проверки HTTP-вставки в ClickHouse."""

import json
from typing import Any

import pytest

from core.contracts import SinkError
from core.models import MetricTable
from infrastructure.clickhouse import ClickHouseEventSink


class FakeResponse:
    """Ответ ClickHouse без сетевого соединения."""

    def __init__(self, status: int, body: str) -> None:
        self.status = status
        self.body = body

    async def __aenter__(self) -> FakeResponse:
        """Открыть фиктивный ответ."""
        return self

    async def __aexit__(self, *_: object) -> None:
        """Закрыть фиктивный ответ."""

    async def text(self) -> str:
        """Вернуть текст ответа."""
        return self.body


class FakeSession:
    """Сессия, сохраняющая параметры запроса."""

    def __init__(self, status: int = 200, body: str = "") -> None:
        self.status = status
        self.body = body
        self.request: dict[str, Any] = {}

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        """Сохранить POST и вернуть фиктивный ответ."""
        self.request = {"url": url, **kwargs}
        return FakeResponse(self.status, self.body)


def test_insert_waits_for_clickhouse_flush() -> None:
    """Запрос передаёт JSONEachRow и ждёт подтверждённой вставки."""
    session = FakeSession()
    sink = ClickHouseEventSink(
        session, "http://clickhouse:8123", "metrics", "metrics", "secret"
    )
    rows = [{"event_id": "one"}, {"event_id": "two"}]
    with pytest.raises(StopIteration):
        sink.write(MetricTable.CLICKS, rows).send(None)

    assert session.request["url"] == "http://clickhouse:8123/"
    assert session.request["params"] == {
        "query": "INSERT INTO metrics.clicks FORMAT JSONEachRow",
        "async_insert": "1",
        "wait_for_async_insert": "1",
        "wait_end_of_query": "1",
    }
    assert [json.loads(line) for line in session.request["data"].splitlines()] == rows


def test_http_error_prevents_success() -> None:
    """Ошибка ClickHouse передаётся ETL как сбой загрузки."""
    session = FakeSession(status=500, body="insert failed")
    sink = ClickHouseEventSink(
        session, "http://clickhouse:8123", "metrics", "metrics", "secret"
    )
    with pytest.raises(SinkError):
        sink.write(MetricTable.CLICKS, [{"event_id": "one"}]).send(None)
