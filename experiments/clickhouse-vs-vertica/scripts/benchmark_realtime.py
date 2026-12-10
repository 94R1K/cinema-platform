import argparse
import csv
import random
import statistics
import threading
import time
from datetime import UTC, date, datetime
from io import StringIO

from config import COLUMNS, RAW_RESULTS_DIR, ensure_result_dirs, env_int
from db import close_connection, connect, execute
from events import make_event
from queries import QUERIES


def percentile(values: list[float], percent: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(round((len(ordered) - 1) * percent), len(ordered) - 1)]


def insert_batch(
    engine: str,
    connection: object,
    rows: list[tuple[object, ...]],
) -> None:
    if engine == "clickhouse":
        columns = ", ".join(COLUMNS)
        clickhouse_rows = [
            (
                row[0],
                datetime.strptime(row[1], "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=UTC),
                date.fromisoformat(row[2]),
                *row[3:],
            )
            for row in rows
        ]
        connection.execute(
            f"INSERT INTO benchmark.watch_events ({columns}) VALUES",
            clickhouse_rows,
        )
        return

    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(rows)
    buffer.seek(0)
    cursor = connection.cursor()
    try:
        cursor.copy(
            "COPY benchmark.watch_events (event_id, event_time, event_date, film_id, user_id, country, device, event_type, watch_seconds, progress_percent) "
            "FROM STDIN DELIMITER ',' ENCLOSED BY '\"'",
            buffer,
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()


def run_test(
    engine: str,
    readers: int,
    writers: int,
    duration: int,
    batch_size: int,
) -> None:
    stop = threading.Event()
    lock = threading.Lock()
    metrics: list[dict[str, object]] = []
    queries = list(QUERIES.items())
    start_date = date.today()
    start_time = time.perf_counter()

    def reader(worker_id: int) -> None:
        connection = connect(engine)
        index = worker_id % len(queries)
        try:
            while not stop.is_set():
                query_name, sql = queries[index]
                index = (index + 1) % len(queries)
                started = time.perf_counter()
                error = ""
                rows_count = 0
                try:
                    _, rows_count = execute(engine, connection, sql)
                except Exception as exc:  # noqa: BLE001
                    error = f"{type(exc).__name__}: {exc}"
                elapsed_ms = (time.perf_counter() - started) * 1000
                with lock:
                    metrics.append(
                        {
                            "engine": engine,
                            "operation": "read",
                            "worker_id": worker_id,
                            "query": query_name,
                            "rows": rows_count,
                            "elapsed_ms": round(elapsed_ms, 3),
                            "error": error,
                        }
                    )
                if error:
                    time.sleep(0.1)
        finally:
            close_connection(connection)

    def writer(worker_id: int) -> None:
        connection = connect(engine)
        rng = random.Random(env_int("DATA_SEED", 42) + worker_id + 10_000)
        batch_number = 0
        try:
            while not stop.is_set():
                event_id_start = (
                    10_000_001
                    + worker_id * 1_000_000_000_000
                    + batch_number * batch_size
                )
                rows = [
                    make_event(event_id_start + offset, rng, start_date, 1)
                    for offset in range(batch_size)
                ]
                # Measure database insertion separately from Python event generation.
                batch_start = time.perf_counter()
                error = ""
                try:
                    insert_batch(engine, connection, rows)
                except Exception as exc:  # noqa: BLE001
                    error = f"{type(exc).__name__}: {exc}"
                elapsed_ms = (time.perf_counter() - batch_start) * 1000
                with lock:
                    metrics.append(
                        {
                            "engine": engine,
                            "operation": "write",
                            "worker_id": worker_id,
                            "query": "INSERT_BATCH",
                            "rows": 0 if error else len(rows),
                            "elapsed_ms": round(elapsed_ms, 3),
                            "error": error,
                        }
                    )
                batch_number += 1
                if error:
                    time.sleep(0.2)
        finally:
            close_connection(connection)

    print(
        f"{engine}: readers={readers}, writers={writers}, duration={duration}s, batch={batch_size}"
    )
    threads = [
        threading.Thread(target=reader, args=(i,), daemon=True) for i in range(readers)
    ]
    threads += [
        threading.Thread(target=writer, args=(i,), daemon=True) for i in range(writers)
    ]
    for thread in threads:
        thread.start()
    time.sleep(duration)
    stop.set()
    for thread in threads:
        thread.join()
    elapsed = time.perf_counter() - start_time

    read_samples = [
        float(row["elapsed_ms"])
        for row in metrics
        if row["operation"] == "read" and not row["error"]
    ]
    write_samples = [row for row in metrics if row["operation"] == "write"]
    read_errors = sum(
        1 for row in metrics if row["operation"] == "read" and row["error"]
    )
    write_errors = sum(1 for row in write_samples if row["error"])
    inserted_rows = sum(int(row["rows"]) for row in write_samples)
    summary = {
        "engine": engine,
        "readers": readers,
        "writers": writers,
        "duration_seconds": round(elapsed, 3),
        "inserted_rows": inserted_rows,
        "insert_rows_per_second": round(inserted_rows / elapsed, 2) if elapsed else 0,
        "write_batches": len(write_samples),
        "write_errors": write_errors,
        "read_queries": len(read_samples) + read_errors,
        "read_errors": read_errors,
        "read_avg_ms": round(statistics.mean(read_samples), 3) if read_samples else 0,
        "read_p95_ms": round(percentile(read_samples, 0.95), 3),
        "read_max_ms": round(max(read_samples), 3) if read_samples else 0,
    }

    raw_path = RAW_RESULTS_DIR / f"raw_realtime_{engine}.csv"
    with raw_path.open("w", encoding="utf-8", newline="") as file:
        fields = [
            "engine",
            "operation",
            "worker_id",
            "query",
            "rows",
            "elapsed_ms",
            "error",
        ]
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(metrics)

    summary_path = RAW_RESULTS_DIR / f"summary_realtime_{engine}.csv"
    write_header = not summary_path.exists()
    with summary_path.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(summary))
        if write_header:
            writer.writeheader()
        writer.writerow(summary)
    print(
        f"{engine}: inserted={inserted_rows:,} ({summary['insert_rows_per_second']:,.0f} rows/sec), read P95={summary['read_p95_ms']} ms, errors={read_errors + write_errors}"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=("clickhouse", "vertica"), required=True)
    parser.add_argument("--readers", type=int, default=4)
    parser.add_argument("--writers", type=int, default=2)
    parser.add_argument("--duration", type=int, default=300)
    parser.add_argument("--batch-size", type=int, default=1000)
    args = parser.parse_args()
    if min(args.readers, args.writers, args.duration, args.batch_size) < 1:
        raise SystemExit("Все параметры должны быть больше нуля")
    ensure_result_dirs()
    (RAW_RESULTS_DIR / f"summary_realtime_{args.engine}.csv").unlink(missing_ok=True)
    run_test(args.engine, args.readers, args.writers, args.duration, args.batch_size)


if __name__ == "__main__":
    main()
