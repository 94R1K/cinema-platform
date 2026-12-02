import argparse
import csv

from config import RAW_RESULTS_DIR, ensure_result_dirs
from db import connect, close_connection

CH_SQL = """
    SELECT
        table,
        sum(rows) AS rows_count,
        sum(bytes_on_disk) AS disk_size_bytes
    FROM system.parts
    WHERE database = 'benchmark' AND table = 'watch_events' AND active
    GROUP BY table
"""

VERTICA_SQL = """
    SELECT
      anchor_table_name,
      SUM(row_count)  AS rows_count,
      SUM(used_bytes) AS disk_size_bytes
    FROM v_monitor.projection_storage
    WHERE projection_schema = 'benchmark'
    AND anchor_table_name = 'watch_events'
    GROUP BY anchor_table_name
"""


def fetch_storage_stats(engine: str) -> list[dict[str, int | str]]:
    connection = connect(engine)
    try:
        sql = CH_SQL if engine == "clickhouse" else VERTICA_SQL
        if engine == "clickhouse":
            rows = connection.execute(sql)
        else:
            cursor = connection.cursor()
            try:
                cursor.execute(sql)
                rows = cursor.fetchall()
            finally:
                cursor.close()
        
        result: list[dict[str, int | str]] = []
        for table_name, rows_count, disk_size_bytes in rows:
            size_bytes = int(disk_size_bytes or 0)
            result.append(
                {
                    "engine": engine,
                    "table": str(table_name),
                    "rows_count": int(rows_count or 0),
                    "disk_size_bytes": size_bytes,
                    "disk_size_mib": round(size_bytes / 1024 / 1024, 3),
                }
            )
        return result
    finally:
        close_connection(connection)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Получение количества строк и размера таблицы на диске"
    )
    parser.add_argument(
        "--engine",
        choices=("clickhouse", "vertica", "both"),
        default="both",
    )
    args = parser.parse_args()
    
    ensure_result_dirs()
    engines = ("clickhouse", "vertica") if args.engine == "both" else (
        args.engine,
    )
    
    stats: list[dict[str, int | str]] = []
    for engine in engines:
        engine_stats = fetch_storage_stats(engine)
        if not engine_stats:
            print(
                f"{engine}: таблица benchmark.watch_events не найдена или пуста"
            )
            continue
        stats.extend(engine_stats)
        for row in engine_stats:
            print(
                f"{engine}: table={row['table']}, "
                f"rows={row['rows_count']:,}, "
                f"disk={row['disk_size_mib']:.2f} MiB"
            )
    
    output = RAW_RESULTS_DIR / "storage_stats.csv"
    fieldnames = [
        "engine",
        "table",
        "rows_count",
        "disk_size_bytes",
        "disk_size_mib",
    ]
    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(stats)
    
    print(f"Результаты сохранены в {output}")


if __name__ == "__main__":
    main()
