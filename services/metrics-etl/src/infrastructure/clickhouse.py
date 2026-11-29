"""Асинхронная загрузка пачек в HTTP-интерфейс ClickHouse."""

import json
from collections.abc import Sequence
from typing import Any

from aiohttp import ClientError, ClientSession, encode_basic_auth

from core.contracts import EventSinkABC, SinkError
from core.models import MetricTable


class ClickHouseEventSink(EventSinkABC):
    """Записывает JSONEachRow и ждёт сброса асинхронной вставки на диск."""

    def __init__(
        self,
        session: ClientSession,
        url: str,
        database: str,
        user: str,
        password: str,
    ) -> None:
        self._session = session
        self._url = url.rstrip("/") + "/"
        self._database = database
        self._headers = {"Authorization": encode_basic_auth(user, password)}

    async def write(
        self,
        table: MetricTable,
        rows: Sequence[dict[str, Any]],
    ) -> None:
        """Отправить ограниченную пачку и проверить ответ ClickHouse."""
        if not rows:
            return

        body = "\n".join(json.dumps(row, separators=(",", ":")) for row in rows)
        query = f"INSERT INTO {self._database}.{table.value} FORMAT JSONEachRow"
        params = {
            "query": query,
            "async_insert": "1",
            "wait_for_async_insert": "1",
            "wait_end_of_query": "1",
        }
        try:
            async with self._session.post(
                self._url,
                params=params,
                headers=self._headers,
                data=body.encode("utf-8"),
            ) as response:
                response_body = await response.text()
                if response.status != 200:
                    raise SinkError(
                        f"ClickHouse returned {response.status}: {response_body[:500]}"
                    )
        except (ClientError, TimeoutError) as exc:
            raise SinkError("ClickHouse request failed") from exc
