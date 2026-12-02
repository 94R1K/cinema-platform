import argparse
import csv
import statistics
import time

from config import RAW_RESULTS_DIR, ensure_result_dirs
from db import connect, close_connection, execute
from queries import QUERIES


def percentile(values: list[float], percent: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(int(round((len(ordered) - 1) * percent)), len(ordered) - 1)
    return ordered[index]


def run_engine(engine: str, repeats: int, output_name: str) -> None:
    connection = connect(engine)
    raw_rows: list[dict[str, object]] = []
    summary_rows: list[dict[str, object]] = []
    try:
        for query_name, sql in QUERIES.items():
            execute(
                engine, connection, sql
            )  # Прогрев кэшей и компиляция плана.
            samples: list[float] = []
            for iteration in range(1, repeats + 1):
                started = time.perf_counter()
                result, rows_count = execute(engine, connection, sql)
                elapsed_ms = (time.perf_counter() - started) * 1000
                samples.append(elapsed_ms)
                raw_rows.append(
                    {
                        "engine": engine, "query": query_name,
                        "iteration": iteration,
                        "elapsed_ms": round(elapsed_ms, 3),
                        "rows_returned": rows_count,
                        "error": "",
                    }
                )
            summary_rows.append(
                {
                    "engine": engine,
                    "query": query_name,
                    "runs": repeats,
                    "avg_ms": round(statistics.mean(samples), 3),
                    "median_ms": round(statistics.median(samples), 3),
                    "p95_ms": round(percentile(samples, 0.95), 3),
                    "min_ms": round(min(samples), 3),
                    "max_ms": round(max(samples), 3),
                }
            )
            print(
                f"{engine} {query_name}: median={statistics.median(samples):.2f} ms, p95={percentile(samples, 0.95):.2f} ms"
            )
    finally:
        close_connection(connection)
    
    raw_path = RAW_RESULTS_DIR / output_name
    summary_path = RAW_RESULTS_DIR / output_name.replace("raw_", "summary_")
    with raw_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(raw_rows[0]))
        writer.writeheader()
        writer.writerows(raw_rows)
    with summary_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(summary_rows[0]))
        writer.writeheader()
        writer.writerows(summary_rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--engine", choices=("clickhouse", "vertica", "both"), default="both"
    )
    parser.add_argument("--repeats", type=int, default=10)
    args = parser.parse_args()
    if args.repeats < 1:
        raise SystemExit("repeats должен быть больше нуля")
    ensure_result_dirs()
    engines = ("clickhouse", "vertica") if args.engine == "both" else (
        args.engine,
    )
    for engine in engines:
        run_engine(engine, args.repeats, f"raw_queries_{engine}.csv")


if __name__ == "__main__":
    main()
