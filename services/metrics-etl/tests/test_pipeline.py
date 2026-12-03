"""Проверки преобразования событий и порядка подтверждения Kafka."""

import asyncio
import json
from collections.abc import Coroutine, Sequence
from typing import Any
from uuid import uuid4

import pytest

from core.contracts import (
    DeadLetterError,
    DeadLetterPublisherABC,
    EventSinkABC,
    EventSourceABC,
    InvalidEventError,
    InvalidRowError,
    SinkError,
)
from core.events import TOPIC_MODELS
from core.models import EventRecord, MetricTable
from services.pipeline import MetricsETL
from services.transformer import MetricEventTransformer

VISITOR_ID = str(uuid4())
SESSION_ID = str(uuid4())
FILM_ID = str(uuid4())


def make_record(topic: str, details: dict[str, Any], offset: int = 10) -> EventRecord:
    """Создать сообщение с общими полями формата API метрик."""
    event_type = topic.removeprefix("metrics.")
    payload = {
        "event_id": str(uuid4()),
        "event_type": event_type,
        "visitor_id": VISITOR_ID,
        "session_id": SESSION_ID,
        "occurred_at": "2026-11-28T14:30:00Z",
        **details,
    }
    return EventRecord(topic, 0, offset, json.dumps(payload).encode())


def finish(coroutine: Coroutine[Any, Any, Any]) -> Any:
    """Завершить корутину с немедленными тестовыми зависимостями."""
    with pytest.raises(StopIteration) as result:
        coroutine.send(None)
    return result.value.value


@pytest.mark.parametrize(
    ("topic", "table", "details"),
    [
        (
            "metrics.click",
            MetricTable.CLICKS,
            {"element_type": "film", "element_id": FILM_ID, "page_path": "/films"},
        ),
        (
            "metrics.page_view",
            MetricTable.PAGE_VIEWS,
            {"page_path": "/films", "duration_ms": 4500},
        ),
        (
            "metrics.quality_change",
            MetricTable.QUALITY_CHANGES,
            {
                "film_id": FILM_ID,
                "previous_quality": "720p",
                "new_quality": "1080p",
                "position_ms": 1000,
            },
        ),
        (
            "metrics.video_completed",
            MetricTable.VIDEO_COMPLETIONS,
            {"film_id": FILM_ID, "watch_duration_ms": 80000},
        ),
        (
            "metrics.search_filter",
            MetricTable.SEARCH_FILTERS,
            {"filters": {"genre_ids": [str(uuid4())], "rating_gte": 7}},
        ),
    ],
)
def test_all_event_types_transform(
    topic: str, table: MetricTable, details: dict[str, Any]
) -> None:
    """Все топики дают строки своих таблиц без поля авторизованного пользователя."""
    row = MetricEventTransformer().transform(make_record(topic, details))
    assert row is not None
    assert row.table == table
    assert row.data["visitor_id"] == VISITOR_ID
    assert row.data["occurred_at"] == "2026-11-28 14:30:00.000"
    assert "user_id" not in row.data
    assert "event_type" not in row.data
    if table == MetricTable.SEARCH_FILTERS:
        assert row.data["rating_gte"] == 7
        assert "filters" not in row.data


def test_mismatched_event_type_is_rejected() -> None:
    """Несоответствие топика и типа сообщения требует разбора."""
    record = make_record(
        "metrics.click",
        {"event_type": "page_view", "page_path": "/films", "duration_ms": 1},
    )
    with pytest.raises(InvalidEventError, match="проверку схемы"):
        MetricEventTransformer().transform(record)


class FakeSource(EventSourceABC):
    """Источник, записывающий порядок подтверждений."""

    def __init__(self, trace: list[str]) -> None:
        self.trace = trace

    async def start(self) -> None:
        """Имитировать подключение."""

    async def stop(self) -> None:
        """Имитировать закрытие."""

    async def read_batch(self) -> list[EventRecord]:
        """Вернуть пустую пачку для выполнения контракта."""
        return []

    async def commit(self) -> None:
        """Отметить подтверждение смещений."""
        self.trace.append("commit")


class FakeSink(EventSinkABC):
    """Хранилище, отмечающее запись или имитирующее отказ."""

    def __init__(self, trace: list[str], fail: bool = False) -> None:
        self.trace = trace
        self.fail = fail

    async def write(self, table: MetricTable, rows: Sequence[dict[str, Any]]) -> None:
        """Сохранить порядок операций для проверки."""
        self.trace.append(f"write:{table.value}:{len(rows)}")
        if self.fail:
            raise SinkError("ClickHouse недоступен")


class FakeDeadLetters(DeadLetterPublisherABC):
    """Записывает подтверждённые публикации проблемных событий."""

    def __init__(self, trace: list[str], fail: bool = False) -> None:
        self.trace = trace
        self.fail = fail
        self.messages: list[
            tuple[EventRecord, MetricTable | None, dict[str, Any] | None, str]
        ] = []

    async def publish(
        self,
        record: EventRecord,
        table: MetricTable | None,
        row: dict[str, Any] | None,
        reason: str,
    ) -> None:
        self.trace.append(f"dlq:{record.offset}")
        if self.fail:
            raise DeadLetterError("Kafka не подтвердила запись")
        self.messages.append((record, table, row, reason))


class RejectingSink(FakeSink):
    """Имитирует отказ ClickHouse только для одной строки пачки."""

    async def write(self, table: MetricTable, rows: Sequence[dict[str, Any]]) -> None:
        self.trace.append("write:" + ",".join(str(row["element_id"]) for row in rows))
        if any(row["element_id"] == "bad" for row in rows):
            raise InvalidRowError("Некорректное значение element_id")


def test_commit_follows_successful_write() -> None:
    """Смещение подтверждается после записи, включая несколько топиков."""
    trace: list[str] = []
    source = FakeSource(trace)
    sink = FakeSink(trace)
    pipeline = MetricsETL(
        source, MetricEventTransformer(), sink, FakeDeadLetters(trace), 2
    )
    records = [
        make_record(
            "metrics.click",
            {"element_type": "film", "element_id": FILM_ID, "page_path": "/films"},
        ),
        make_record("metrics.page_view", {"page_path": "/films", "duration_ms": 1}),
    ]
    finish(pipeline.process_batch(records))
    assert trace == ["write:clicks:1", "write:page_views:1", "commit"]


def test_failed_write_does_not_commit() -> None:
    """Отказ ClickHouse сохраняет смещения Kafka неподтверждёнными."""
    trace: list[str] = []
    pipeline = MetricsETL(
        FakeSource(trace),
        MetricEventTransformer(),
        FakeSink(trace, fail=True),
        FakeDeadLetters(trace),
        2,
    )
    record = make_record("metrics.page_view", {"page_path": "/films", "duration_ms": 1})
    with pytest.raises(SinkError):
        finish(pipeline.process_batch([record]))
    assert trace == ["write:page_views:1"]


def test_bad_row_goes_to_dead_letter_before_later_good_row() -> None:
    """Подтвердить Kafka только после DLQ и записи остальных строк."""
    trace: list[str] = []
    dead_letters = FakeDeadLetters(trace)
    pipeline = MetricsETL(
        FakeSource(trace),
        MetricEventTransformer(),
        RejectingSink(trace),
        dead_letters,
        2,
    )
    first = make_record(
        "metrics.click",
        {"element_type": "film", "element_id": "first", "page_path": "/"},
    )
    bad = make_record(
        "metrics.click",
        {"element_type": "film", "element_id": "bad", "page_path": "/"},
        offset=11,
    )
    last = make_record(
        "metrics.click",
        {"element_type": "film", "element_id": "last", "page_path": "/"},
        offset=12,
    )
    finish(pipeline.process_batch([first, bad, last]))
    assert trace == [
        "write:first,bad,last",
        "write:first",
        "write:bad,last",
        "write:bad",
        "dlq:11",
        "write:last",
        "commit",
    ]
    assert len(dead_letters.messages) == 1
    record, table, row, reason = dead_letters.messages[0]
    assert record is bad
    assert table is MetricTable.CLICKS
    assert row["element_id"] == "bad"
    assert reason == "Некорректное значение element_id"


def test_dead_letter_failure_keeps_kafka_offsets_uncommitted() -> None:
    """При отказе отдельного топика исходная пачка остаётся для повтора."""
    trace: list[str] = []
    pipeline = MetricsETL(
        FakeSource(trace),
        MetricEventTransformer(),
        RejectingSink(trace),
        FakeDeadLetters(trace, fail=True),
        2,
    )
    bad = make_record(
        "metrics.click", {"element_type": "film", "element_id": "bad", "page_path": "/"}
    )
    with pytest.raises(DeadLetterError):
        finish(pipeline.process_batch([bad]))
    assert trace == ["write:bad", "dlq:10"]


def test_invalid_schema_is_published_before_kafka_commit() -> None:
    """Сообщение с ошибкой схемы сохраняется до подтверждения смещения."""
    trace: list[str] = []
    dead_letters = FakeDeadLetters(trace)
    pipeline = MetricsETL(
        FakeSource(trace),
        MetricEventTransformer(),
        FakeSink(trace),
        dead_letters,
        2,
    )
    invalid = make_record(
        "metrics.click",
        {"event_type": "page_view", "page_path": "/films", "duration_ms": 1},
    )

    finish(pipeline.process_batch([invalid]))

    assert trace == ["dlq:10", "commit"]
    assert len(dead_letters.messages) == 1
    record, table, row, reason = dead_letters.messages[0]
    assert record is invalid
    assert table is MetricTable.CLICKS
    assert row is None
    assert "event_type" in reason


def test_invalid_schema_is_not_committed_when_dead_letter_fails() -> None:
    """Без подтверждения DLQ исходное смещение остаётся неподтверждённым."""
    trace: list[str] = []
    pipeline = MetricsETL(
        FakeSource(trace),
        MetricEventTransformer(),
        FakeSink(trace),
        FakeDeadLetters(trace, fail=True),
        2,
    )
    invalid = EventRecord("metrics.click", 0, 10, b"{")

    with pytest.raises(DeadLetterError):
        finish(pipeline.process_batch([invalid]))

    assert trace == ["dlq:10"]


def test_temporary_failure_is_retried_then_next_batch_is_read() -> None:
    """После временного сбоя ETL повторяет запись и читает новую пачку."""
    trace: list[str] = []

    class FiniteSource(FakeSource):
        def __init__(self) -> None:
            super().__init__(trace)
            self.batches = [
                [
                    make_record(
                        "metrics.page_view",
                        {"page_path": "/first", "duration_ms": 1},
                    )
                ],
                [
                    make_record(
                        "metrics.page_view",
                        {"page_path": "/next", "duration_ms": 2},
                    )
                ],
            ]

        async def read_batch(self) -> list[EventRecord]:
            trace.append("read")
            if self.batches:
                return self.batches.pop(0)
            raise StopAsyncIteration

        async def stop(self) -> None:
            trace.append("stop")

    class RetryOnceSink(FakeSink):
        def __init__(self) -> None:
            super().__init__(trace)
            self.attempts = 0

        async def write(
            self, table: MetricTable, rows: Sequence[dict[str, Any]]
        ) -> None:
            self.attempts += 1
            trace.append(f"write:{rows[0]['page_path']}")
            if self.attempts == 1:
                raise SinkError("Временный сбой ClickHouse")

    pipeline = MetricsETL(
        FiniteSource(),
        MetricEventTransformer(),
        RetryOnceSink(),
        FakeDeadLetters(trace),
        0.001,
    )
    with pytest.raises(StopAsyncIteration):
        asyncio.run(pipeline.run())
    assert trace == [
        "read",
        "write:/first",
        "write:/first",
        "commit",
        "read",
        "write:/next",
        "commit",
        "read",
        "stop",
    ]


def test_retry_after_second_table_failure_does_not_duplicate_clicks() -> None:
    """После успешных кликов ошибка просмотров не увеличивает число кликов."""
    trace: list[str] = []
    records = [
        make_record(
            "metrics.click",
            {"element_type": "film", "element_id": FILM_ID, "page_path": "/"},
        ),
        make_record("metrics.page_view", {"page_path": "/", "duration_ms": 1}),
    ]

    class OneBatchSource(FakeSource):
        def __init__(self) -> None:
            super().__init__(trace)
            self.read = False

        async def read_batch(self) -> list[EventRecord]:
            if self.read:
                raise StopAsyncIteration
            self.read = True
            return records

    class CountingSink(FakeSink):
        def __init__(self) -> None:
            super().__init__(trace)
            self.click_rows: list[dict[str, Any]] = []
            self.view_rows: list[dict[str, Any]] = []
            self.failed_view = False

        async def write(
            self, table: MetricTable, rows: Sequence[dict[str, Any]]
        ) -> None:
            trace.append(f"write:{table.value}")
            if table is MetricTable.PAGE_VIEWS and not self.failed_view:
                self.failed_view = True
                raise SinkError("Временный сбой записи просмотров")
            target = self.click_rows if table is MetricTable.CLICKS else self.view_rows
            target.extend(rows)

    sink = CountingSink()
    pipeline = MetricsETL(
        OneBatchSource(), MetricEventTransformer(), sink, FakeDeadLetters(trace), 0.001
    )
    with pytest.raises(StopAsyncIteration):
        asyncio.run(pipeline.run())

    assert len(sink.click_rows) == 1
    assert len(sink.view_rows) == 1
    assert trace == [
        "write:clicks",
        "write:page_views",
        "write:page_views",
        "commit",
    ]


def test_topics_cover_all_tables() -> None:
    """Каждому виду метрики соответствует ровно одна таблица."""
    assert {table for _, table in TOPIC_MODELS.values()} == set(MetricTable)
