import argparse
import csv
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timezone
from io import StringIO
from pathlib import Path

from config import COLUMNS, DATA_DIR, RAW_RESULTS_DIR, ensure_result_dirs
from db import close_connection, connect

TABLE = "benchmark.watch_events"


def load_clickhouse(path: Path, batch_size: int) -> int:
    """Загружает один CSV-файл в ClickHouse порциями через Native TCP."""
    client = connect("clickhouse")
    loaded = 0
    
    try:
        batch: list[tuple[object, ...]] = []
        with path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != list(COLUMNS):
                raise ValueError(
                    f"Некорректный заголовок CSV в {path.name}: "
                    f"ожидалось {list(COLUMNS)}, получено {reader.fieldnames}"
                )
            
            for row in reader:
                event_time = datetime.strptime(
                    row["event_time"], "%Y-%m-%d %H:%M:%S.%f"
                ).replace(tzinfo=timezone.utc)
                batch.append(
                    (
                        int(row["event_id"]),
                        event_time,
                        date.fromisoformat(row["event_date"]),
                        int(row["film_id"]),
                        int(row["user_id"]),
                        row["country"],
                        row["device"],
                        row["event_type"],
                        int(row["watch_seconds"]),
                        int(row["progress_percent"]),
                    )
                )
                
                if len(batch) == batch_size:
                    client.execute(
                        f"INSERT INTO {TABLE} ({', '.join(COLUMNS)}) VALUES",
                        batch,
                    )
                    loaded += len(batch)
                    batch.clear()
            
            if batch:
                client.execute(
                    f"INSERT INTO {TABLE} ({', '.join(COLUMNS)}) VALUES",
                    batch,
                )
                loaded += len(batch)
        
        return loaded
    finally:
        close_connection(client)


def load_vertica(path: Path, batch_size: int) -> int:
    """Загружает один CSV-файл в Vertica порциями через COPY FROM STDIN."""
    connection = connect("vertica")
    loaded = 0
    copy_query = (
        f"COPY {TABLE} ({', '.join(COLUMNS)}) "
        "FROM STDIN DELIMITER ',' ENCLOSED BY '\"' ENFORCELENGTH ABORT ON ERROR"
    )
    
    try:
        cursor = connection.cursor()
        try:
            with path.open("r", encoding="utf-8", newline="") as file:
                reader = csv.reader(file)
                header = next(reader, None)
                if header != list(COLUMNS):
                    raise ValueError(
                        f"Некорректный заголовок CSV в {path.name}: "
                        f"ожидалось {list(COLUMNS)}, получено {header}"
                    )
                
                batch: list[list[str]] = []
                for row in reader:
                    if len(row) != len(COLUMNS):
                        raise ValueError(
                            f"Некорректное количество колонок в {path.name}, "
                            f"строка {reader.line_num}: ожидалось {len(COLUMNS)}, "
                            f"получено {len(row)}"
                        )
                    
                    batch.append(row)
                    if len(batch) == batch_size:
                        buffer = StringIO()
                        csv.writer(buffer, lineterminator="\n").writerows(
                            batch
                        )
                        buffer.seek(0)
                        cursor.copy(copy_query, buffer)
                        loaded += len(batch)
                        batch.clear()
                
                if batch:
                    buffer = StringIO()
                    csv.writer(buffer, lineterminator="\n").writerows(batch)
                    buffer.seek(0)
                    cursor.copy(copy_query, buffer)
                    loaded += len(batch)
        
        finally:
            cursor.close()
        
        return loaded
    except Exception:
        connection.rollback()
        raise
    finally:
        close_connection(connection)


def load_file(engine: str, path: Path, batch_size: int) -> int:
    if engine == "clickhouse":
        return load_clickhouse(path, batch_size)
    if engine == "vertica":
        return load_vertica(path, batch_size)
    raise ValueError(f"Неизвестная СУБД: {engine}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Загрузка одинаковых CSV в ClickHouse или Vertica"
    )
    parser.add_argument(
        "--engine", choices=("clickhouse", "vertica"), required=True
    )
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1_000,
        help="Количество строк в одной операции загрузки для обеих СУБД",
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    
    if args.workers < 1 or args.batch_size < 1:
        raise SystemExit("workers и batch-size должны быть больше нуля")
    
    ensure_result_dirs()
    files = sorted(args.data_dir.glob("part-*.csv"))
    if not files:
        raise SystemExit(
            f"Не найдены CSV-файлы в {args.data_dir}. "
            "Сначала запусти generate_data.py"
        )
    
    total_rows = 0
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                load_file, args.engine, path, args.batch_size
            ): path
            for path in files
        }
        for future in as_completed(futures):
            path = futures[future]
            rows = future.result()
            total_rows += rows
            print(f"{args.engine}: {path.name}: загружено {rows:,} строк")
    
    elapsed = time.perf_counter() - started
    rows_per_second = total_rows / elapsed if elapsed else 0
    output = RAW_RESULTS_DIR / "load_results.csv"
    write_header = not output.exists() or output.stat().st_size == 0
    
    with output.open("a", encoding="utf-8", newline="") as file:
        fieldnames = [
            "engine",
            "rows",
            "workers",
            "batch_size",
            "elapsed_seconds",
            "rows_per_second",
        ]
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()
        writer.writerow(
            {
                "engine": args.engine,
                "rows": total_rows,
                "workers": args.workers,
                "batch_size": args.batch_size,
                "elapsed_seconds": round(elapsed, 6),
                "rows_per_second": round(rows_per_second, 2),
            }
        )
    
    print(
        f"Итого: {total_rows:,} строк за {elapsed:.2f} сек. "
        f"({rows_per_second:,.0f} строк/сек.)"
    )
    print(f"Результат записан в {output}")


if __name__ == "__main__":
    main()
