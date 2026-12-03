"""Проверки HTTP-вставки в ClickHouse."""

import json
from typing import Any

import pytest

from core.contracts import FatalSinkError, InvalidRowError, SinkError
from core.models import MetricTable
from infrastructure.clickhouse import ClickHouseEventSink


class FakeResponse:
    """Ответ ClickHouse без сетевого соединения."""

    def __init__(self, status: int, body: str, headers: dict[str, str]) -> None:
        self.status = status
        self.body = body
        self.headers = headers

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

    def __init__(
        self,
        status: int = 200,
        body: str = "",
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status = status
        self.body = body
        self.headers = headers or {}
        self.request: dict[str, Any] = {}

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        """Сохранить POST и вернуть фиктивный ответ."""
        self.request = {"url": url, **kwargs}
        return FakeResponse(self.status, self.body, self.headers)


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


@pytest.mark.parametrize(
    ("status", "body", "headers", "error_type"),
    [
        (503, "Временный сбой", {}, SinkError),
        (400, "Некорректная строка", {}, InvalidRowError),
        (500, "Code: 27. Cannot parse input", {}, InvalidRowError),
        (500, "", {"X-ClickHouse-Exception-Code": "321"}, InvalidRowError),
        (200, "", {"X-ClickHouse-Exception-Code": "27"}, InvalidRowError),
        (429, "Перегрузка", {}, SinkError),
        (401, "Неверные учётные данные", {}, FatalSinkError),
        (400, "Code: 60. Unknown table", {}, FatalSinkError),
        (500, "Code: 60. Unknown table", {}, FatalSinkError),
    ],
)
def test_http_error_is_classified(
    status: int,
    body: str,
    headers: dict[str, str],
    error_type: type[Exception],
) -> None:
    """Временный сбой, ошибка строки и ошибка конфигурации различаются."""
    session = FakeSession(status=status, body=body, headers=headers)
    sink = ClickHouseEventSink(
        session, "http://clickhouse:8123", "metrics", "metrics", "secret"
    )
    with pytest.raises(error_type):
        sink.write(MetricTable.CLICKS, [{"event_id": "one"}]).send(None)
