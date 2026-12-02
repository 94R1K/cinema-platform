import argparse
import csv
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from config import RAW_RESULTS_DIR, ensure_result_dirs
from db import connect, close_connection, execute
from queries import QUERIES


def percentile(values: list[float], percent: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[
        min(int(round((len(ordered) - 1) * percent)), len(ordered) - 1)]


def run_test(engine: str, clients: int, warmup: int, duration: int) -> None:
    stop = threading.Event()
    recording = threading.Event()
    lock = threading.Lock()
    metrics: list[dict[str, object]] = []
    query_items = list(QUERIES.items())
    
    def worker(worker_id: int) -> None:
        connection = connect(engine)
        try:
            query_index = worker_id % len(query_items)
            while not stop.is_set():
                query_name, sql = query_items[query_index]
                query_index = (query_index + 1) % len(query_items)
                started = time.perf_counter()
                error = ""
                rows_count = 0
                try:
                    _, rows_count = execute(engine, connection, sql)
                except Exception as exc:  # noqa: BLE001
                    error = f"{type(exc).__name__}: {exc}"
                elapsed_ms = (time.perf_counter() - started) * 1000
                if recording.is_set():
                    sample = {
                        "engine": engine,
                        "clients": clients,
                        "worker_id": worker_id,
                        "query": query_name,
                        "elapsed_ms": round(elapsed_ms, 3),
                        "rows_returned": rows_count,
                        "error": error,
                    }
                    with lock:
                        metrics.append(sample)
                if error:
                    time.sleep(0.1)
        finally:
            close_connection(connection)
    
    print(
        f"{engine}: клиентов={clients}, прогрев={warmup}s, замер={duration}s"
    )
    with ThreadPoolExecutor(max_workers=clients) as pool:
        futures = [pool.submit(worker, index) for index in range(clients)]
        time.sleep(warmup)
        start = time.perf_counter()
        recording.set()
        time.sleep(duration)
        recording.clear()
        stop.set()
        for future in futures:
            future.result()
    elapsed = time.perf_counter() - start
    
    successful = [float(row["elapsed_ms"]) for row in metrics if
                  not row["error"]]
    errors = sum(1 for row in metrics if row["error"])
    qps = len(successful) / elapsed if elapsed else 0
    attempted_qps = len(metrics) / elapsed if elapsed else 0
    summary = {
        "engine": engine,
        "clients": clients,
        "duration_seconds": round(elapsed, 3),
        "queries": len(metrics),
        "errors": errors,
        "qps": round(qps, 3),
        "attempted_qps": round(attempted_qps, 3),
        "avg_ms": round(statistics.mean(successful), 3) if successful else 0,
        "p50_ms": round(percentile(successful, 0.50), 3),
        "p95_ms": round(percentile(successful, 0.95), 3),
        "max_ms": round(max(successful), 3) if successful else 0,
    }
    
    raw_path = RAW_RESULTS_DIR / f"raw_concurrency_{engine}_{clients}.csv"
    with raw_path.open("w", encoding="utf-8", newline="") as file:
        fields = [
            "engine", "clients", "worker_id", "query", "elapsed_ms",
            "rows_returned", "error"
        ]
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(metrics)
    
    summary_path = RAW_RESULTS_DIR / f"summary_concurrency_{engine}.csv"
    write_header = not summary_path.exists()
    with summary_path.open("a", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(summary))
        if write_header:
            writer.writeheader()
        writer.writerow(summary)
    print(
        f"{engine}: QPS={qps:.2f}, P95={summary['p95_ms']} ms, errors={errors}"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--engine", choices=("clickhouse", "vertica", "both"), default="both"
    )
    parser.add_argument(
        "--clients", type=int, nargs="+", default=[1, 4, 8, 16]
    )
    parser.add_argument("--warmup", type=int, default=10)
    parser.add_argument("--duration", type=int, default=30)
    args = parser.parse_args()
    if any(
        value < 1 for value in args.clients
    ) or args.warmup < 0 or args.duration < 1:
        raise SystemExit("Некорректные параметры нагрузки")
    ensure_result_dirs()
    engines = ("clickhouse", "vertica") if args.engine == "both" else (
        args.engine,
    )
    for engine in engines:
        (RAW_RESULTS_DIR / f"summary_concurrency_{engine}.csv").unlink(
            missing_ok=True
        )
        for clients in args.clients:
            run_test(engine, clients, args.warmup, args.duration)


if __name__ == "__main__":
    main()
