"""Асинхронная загрузка пачек в HTTP-интерфейс ClickHouse."""

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from aiohttp import ClientError, ClientSession, encode_basic_auth

from core.contracts import EventSinkABC, FatalSinkError, InvalidRowError, SinkError
from core.models import MetricTable

DATA_ERROR_CODES = frozenset(
    {
        6,  # CANNOT_PARSE_TEXT
        7,  # INCORRECT_NUMBER_OF_COLUMNS
        25,  # CANNOT_PARSE_ESCAPE_SEQUENCE
        26,  # CANNOT_PARSE_QUOTED_STRING
        27,  # CANNOT_PARSE_INPUT_ASSERTION_FAILED
        32,  # ATTEMPT_TO_READ_AFTER_EOF
        33,  # CANNOT_READ_ALL_DATA
        38,  # CANNOT_PARSE_DATE
        41,  # CANNOT_PARSE_DATETIME
        53,  # TYPE_MISMATCH
        70,  # CANNOT_CONVERT_TYPE
        72,  # CANNOT_PARSE_NUMBER
        117,  # INCORRECT_DATA
        120,  # CANNOT_INSERT_VALUE_OF_DIFFERENT_SIZE_INTO_TUPLE
        130,  # CANNOT_READ_ARRAY_FROM_TEXT
        169,  # BAD_TYPE_OF_FIELD
        321,  # VALUE_IS_OUT_OF_RANGE_OF_DATA_TYPE
        349,  # CANNOT_INSERT_NULL_IN_ORDINARY_COLUMN
        376,  # CANNOT_PARSE_UUID
        407,  # DECIMAL_OVERFLOW
        467,  # CANNOT_PARSE_BOOL
        469,  # VIOLATED_CONSTRAINT
    }
)
FATAL_ERROR_CODES = frozenset(
    {
        60,  # UNKNOWN_TABLE
        62,  # SYNTAX_ERROR
        81,  # UNKNOWN_DATABASE
        497,  # ACCESS_DENIED
        516,  # AUTHENTICATION_FAILED
    }
)
ERROR_CODE_PATTERN = re.compile(r"\bCode:\s*(\d+)")


def _clickhouse_error_code(headers: Mapping[str, str], body: str) -> int | None:
    header = headers.get("X-ClickHouse-Exception-Code")
    if header is not None and str(header).isdecimal():
        return int(header)
    match = ERROR_CODE_PATTERN.search(body)
    return int(match.group(1)) if match else None


def _raise_insert_error(status: int, code: int | None, body: str) -> None:
    reason = f"ClickHouse отклонил INSERT: HTTP {status}"
    if code is not None:
        reason += f", код {code}"
    if body:
        reason += f": {body[:500]}"

    if status in (408, 429):
        raise SinkError(reason)
    if code in FATAL_ERROR_CODES:
        raise FatalSinkError(reason)
    if code in DATA_ERROR_CODES or status in (413, 422):
        raise InvalidRowError(reason)
    if status == 400 and code is None:
        raise InvalidRowError(reason)
    if status >= 500:
        raise SinkError(reason)
    raise FatalSinkError(reason)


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
                error_code = _clickhouse_error_code(response.headers, response_body)
                if response.status != 200 or error_code not in (None, 0):
                    _raise_insert_error(
                        response.status,
                        error_code,
                        response_body,
                    )
        except (ClientError, TimeoutError) as exc:
            raise SinkError("Не удалось выполнить запрос к ClickHouse") from exc
