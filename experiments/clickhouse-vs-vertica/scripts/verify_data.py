import argparse
from datetime import datetime, timezone

from db import connect, close_connection

CHECK_SQL = """
    SELECT
        COUNT(*)           AS rows_count,
        SUM(event_id)      AS event_id_sum,
        SUM(watch_seconds) AS watch_seconds_sum,
        MIN(event_time)    AS min_event_time,
        MAX(event_time)    AS max_event_time
    FROM benchmark.watch_events
"""


def get_engine_stats(engine: str) -> tuple[object, ...]:
    connection = connect(engine)
    try:
        if engine == "clickhouse":
            rows = connection.execute(CHECK_SQL)
            return rows[0]
        
        cursor = connection.cursor()
        try:
            cursor.execute(CHECK_SQL)
            result = cursor.fetchone()
            if result is None:
                raise RuntimeError(
                    f"{engine}: запрос проверки не вернул строку"
                )
            return result
        finally:
            cursor.close()
    finally:
        close_connection(connection)


def normalize_result(result: tuple[object, ...]) -> tuple[object, ...]:
    normalized: list[object] = []
    for value in result:
        if isinstance(value, datetime) and value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        normalized.append(value)
    return tuple(normalized)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--engine", choices=("clickhouse", "vertica", "both"), default="both"
    )
    args = parser.parse_args()
    engines = ("clickhouse", "vertica") if args.engine == "both" else (
        args.engine,
    )
    
    results: dict[str, tuple[object, ...]] = {}
    for engine in engines:
        result = normalize_result(get_engine_stats(engine))
        results[engine] = result
        print(
            f"{engine}: rows={result[0]}, event_id_sum={result[1]}, "
            f"watch_seconds_sum={result[2]}, min={result[3]}, max={result[4]}"
        )
    
    if len(results) == 2:
        clickhouse_result = results["clickhouse"]
        vertica_result = results["vertica"]
        if clickhouse_result != vertica_result:
            raise SystemExit(
                "ОШИБКА: контрольные значения ClickHouse и Vertica не совпадают. "
                "Не запускай бенчмарк до выяснения причины."
            )
        print("OK: контрольные значения ClickHouse и Vertica совпадают.")


if __name__ == "__main__":
    main()
