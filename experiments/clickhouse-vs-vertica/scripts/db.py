from typing import Any

import vertica_python
from clickhouse_driver import Client
from config import clickhouse_config, vertica_config


def connect(engine: str) -> Any:
    if engine == "clickhouse":
        return Client(
            **clickhouse_config(),
            connect_timeout=10,
            send_receive_timeout=300,
        )
    if engine == "vertica":
        return vertica_python.connect(**vertica_config())
    raise ValueError(f"Неизвестная СУБД: {engine}")


def close_connection(connection: Any) -> None:
    try:
        if isinstance(connection, Client):
            connection.disconnect_connection()
        else:
            connection.close()
    except Exception:  # noqa: BLE001, S110
        pass


def execute(
    engine: str,
    connection: Any,
    sql: str,
) -> tuple[list[tuple[Any, ...]], int]:
    if engine == "clickhouse":
        rows = list(connection.execute(sql))
        return rows, len(rows)

    cursor = connection.cursor()
    try:
        cursor.execute(sql)
        rows = cursor.fetchall()
        return rows, len(rows)
    finally:
        cursor.close()
