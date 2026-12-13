import argparse
import asyncio
import csv
import json
import platform
import time
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from typing import Any

from sqlalchemy import func, select, text

from app.benchmark.measure import run_runner
from app.benchmark.runners import MongoRunner, PostgresRunner
from app.data.loaders import load_mongodb, load_postgres
from app.db.mongo import MongoDatabase
from app.db.postgres import PostgresDatabase
from app.models.mongo import (
    BookmarkDocument,
    RatingDocument,
    ReviewDocument,
    ReviewVoteDocument,
)
from app.models.postgres import Bookmark, Rating, Review, ReviewVote
from app.settings import Settings

BACKENDS = ("both", "mongo", "postgres")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ugc-storage-benchmark",
        description="Benchmark MongoDB/Beanie against PostgreSQL/SQLAlchemy for UGC workloads.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    for command in ("init", "reset", "generate", "stats"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--backend", choices=BACKENDS, default="both")

    benchmark = subparsers.add_parser("benchmark")
    benchmark.add_argument("--backend", choices=BACKENDS, default="both")
    benchmark.add_argument("--operations", type=int, default=None)
    benchmark.add_argument("--concurrency", type=int, default=None)
    benchmark.add_argument("--warmup", type=int, default=None)

    return parser.parse_args()


def selected_backends(value: str) -> list[str]:
    if value == "both":
        return ["mongo", "postgres"]
    return [value]


def package_version(package_name: str) -> str | None:
    try:
        return version(package_name)
    except PackageNotFoundError:
        return None


async def command_init(settings: Settings, backends: list[str]) -> None:
    for backend in backends:
        if backend == "mongo":
            database = MongoDatabase(settings)
            try:
                await database.initialize()
            finally:
                await database.close()
        else:
            database = PostgresDatabase(settings)
            try:
                await database.initialize()
            finally:
                await database.close()
        print(f"Initialized {backend}")


async def command_reset(settings: Settings, backends: list[str]) -> None:
    for backend in backends:
        if backend == "mongo":
            database = MongoDatabase(settings)
            try:
                await database.reset()
            finally:
                await database.close()
        else:
            database = PostgresDatabase(settings)
            try:
                await database.reset()
            finally:
                await database.close()
        print(f"Reset {backend}")


async def command_generate(settings: Settings, backends: list[str]) -> None:
    for backend in backends:
        if backend == "mongo":
            database = MongoDatabase(settings)
            try:
                await database.initialize()
                await load_mongodb(database, settings)
            finally:
                await database.close()
        else:
            database = PostgresDatabase(settings)
            try:
                await database.initialize()
                await load_postgres(database, settings)
            finally:
                await database.close()


async def mongo_stats_for_database(database: MongoDatabase) -> dict[str, Any]:
    rows = {
        "ratings": await RatingDocument.get_pymongo_collection().count_documents({}),
        "reviews": await ReviewDocument.get_pymongo_collection().count_documents({}),
        "review_votes": await ReviewVoteDocument.get_pymongo_collection().count_documents(
            {}
        ),
        "bookmarks": await BookmarkDocument.get_pymongo_collection().count_documents(
            {}
        ),
    }
    db_stats = await database.database.command("dbStats")
    return {
        "rows": rows,
        "storage_bytes": {
            "data": int(db_stats.get("dataSize", 0)),
            "storage": int(db_stats.get("storageSize", 0)),
            "indexes": int(db_stats.get("indexSize", 0)),
            "total": int(db_stats.get("totalSize", 0)),
        },
    }


async def mongo_stats(settings: Settings) -> dict[str, Any]:
    database = MongoDatabase(settings)
    try:
        await database.initialize()
        return await mongo_stats_for_database(database)
    finally:
        await database.close()


async def postgres_stats_for_database(database: PostgresDatabase) -> dict[str, Any]:
    models = {
        "ratings": Rating,
        "reviews": Review,
        "review_votes": ReviewVote,
        "bookmarks": Bookmark,
    }
    rows: dict[str, int] = {}
    async with database.sessions() as session:
        for name, model in models.items():
            rows[name] = int(
                await session.scalar(select(func.count()).select_from(model)) or 0
            )
        database_bytes = int(
            await session.scalar(text("SELECT pg_database_size(current_database())"))
            or 0
        )
        table_result = await session.execute(
            text(
                "SELECT relname, pg_total_relation_size(oid) "
                "FROM pg_class "
                "WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace "
                "ORDER BY relname"
            )
        )
        table_sizes = {name: int(size) for name, size in table_result.all()}
    return {
        "rows": rows,
        "storage_bytes": {"database_total": database_bytes, "tables": table_sizes},
    }


async def postgres_stats(settings: Settings) -> dict[str, Any]:
    database = PostgresDatabase(settings)
    try:
        await database.initialize()
        return await postgres_stats_for_database(database)
    finally:
        await database.close()


async def command_stats(settings: Settings, backends: list[str]) -> None:
    for backend in backends:
        stats = (
            await mongo_stats(settings)
            if backend == "mongo"
            else await postgres_stats(settings)
        )
        print(f"{backend}: {json.dumps(stats, ensure_ascii=False)}")


async def command_benchmark(
    settings: Settings,
    backends: list[str],
    operations: int,
    concurrency: int,
    warmup: int,
) -> None:
    if operations <= 0 or concurrency <= 0 or warmup < 0:
        raise ValueError(
            "operations/concurrency must be positive; warmup cannot be negative"
        )
    required_data = (
        settings.ratings_count,
        settings.reviews_count,
        settings.review_votes_count,
        settings.bookmarks_count,
    )
    if min(required_data) <= 0:
        raise ValueError(
            "Benchmark scenario set expects non-empty datasets. Set all DATASET_* counts above zero."
        )

    run_started = datetime.now(UTC)
    all_results: list[dict[str, Any]] = []
    storage_stats: dict[str, Any] = {}
    run_token = (time.time_ns() // 1000) * 1000
    expected_rows = {
        "ratings": settings.ratings_count,
        "reviews": settings.reviews_count,
        "review_votes": settings.review_votes_count,
        "bookmarks": settings.bookmarks_count,
    }

    for backend in backends:
        if backend == "mongo":
            database = MongoDatabase(settings)
            try:
                await database.initialize()
                current_stats = await mongo_stats_for_database(database)
                missing = {
                    name: (current_stats["rows"][name], expected)
                    for name, expected in expected_rows.items()
                    if current_stats["rows"][name] < expected
                }
                if missing:
                    raise RuntimeError(
                        f"MongoDB dataset is missing rows (actual, expected): {missing}. "
                        "Run the generate command first."
                    )
                storage_stats["mongodb-beanie"] = current_stats["storage_bytes"]
                runner = MongoRunner(database, settings, run_token)
                metrics = await run_runner(
                    runner,
                    operations=operations,
                    concurrency=concurrency,
                    warmup=warmup,
                )
                all_results.extend(
                    {"backend": runner.backend, **row} for row in metrics
                )
            finally:
                await database.close()
        else:
            database = PostgresDatabase(settings)
            try:
                await database.initialize()
                current_stats = await postgres_stats_for_database(database)
                missing = {
                    name: (current_stats["rows"][name], expected)
                    for name, expected in expected_rows.items()
                    if current_stats["rows"][name] < expected
                }
                if missing:
                    raise RuntimeError(
                        f"PostgreSQL dataset is missing rows (actual, expected): {missing}. "
                        "Run the generate command first."
                    )
                storage_stats["postgresql-sqlalchemy"] = current_stats["storage_bytes"]
                runner = PostgresRunner(database, settings, run_token)
                metrics = await run_runner(
                    runner,
                    operations=operations,
                    concurrency=concurrency,
                    warmup=warmup,
                )
                all_results.extend(
                    {"backend": runner.backend, **row} for row in metrics
                )
            finally:
                await database.close()

    run_finished = datetime.now(UTC)
    run_id = run_started.strftime("%Y%m%dT%H%M%S%fZ")
    settings.results_dir.mkdir(parents=True, exist_ok=True)
    json_path = settings.results_dir / f"benchmark_{run_id}.json"
    csv_path = settings.results_dir / f"benchmark_{run_id}.csv"

    report = {
        "run_id": run_id,
        "started_at": run_started.isoformat(),
        "finished_at": run_finished.isoformat(),
        "target_latency_ms": 200,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "beanie": package_version("beanie"),
            "pymongo": package_version("pymongo"),
            "sqlalchemy": package_version("SQLAlchemy"),
            "asyncpg": package_version("asyncpg"),
        },
        "dataset": {
            "users": settings.users_count,
            "movies": settings.movies_count,
            "ratings": settings.ratings_count,
            "reviews": settings.reviews_count,
            "review_votes": settings.review_votes_count,
            "bookmarks": settings.bookmarks_count,
            "total_records_per_backend": sum(
                [
                    settings.ratings_count,
                    settings.reviews_count,
                    settings.review_votes_count,
                    settings.bookmarks_count,
                ]
            ),
        },
        "storage_after_initial_load_before_benchmark": storage_stats,
        "workload": {
            "operations_per_scenario": operations,
            "concurrency": concurrency,
            "warmup_operations_per_scenario": warmup,
        },
        "results": all_results,
    }
    json_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    fieldnames = [
        "backend",
        "scenario",
        "description",
        "operations",
        "successful_operations",
        "errors",
        "duration_seconds",
        "throughput_ops_per_sec",
        "latency_avg_ms",
        "latency_p50_ms",
        "latency_p95_ms",
        "latency_p99_ms",
        "latency_max_ms",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for row in all_results:
            writer.writerow({key: row.get(key) for key in fieldnames})

    print(f"JSON report: {json_path}")
    print(f"CSV report:  {csv_path}")


def main() -> None:
    args = parse_args()
    settings = Settings.from_env()
    backends = selected_backends(args.backend)

    if args.command == "init":
        asyncio.run(command_init(settings, backends))
    elif args.command == "reset":
        asyncio.run(command_reset(settings, backends))
    elif args.command == "generate":
        asyncio.run(command_generate(settings, backends))
    elif args.command == "stats":
        asyncio.run(command_stats(settings, backends))
    elif args.command == "benchmark":
        asyncio.run(
            command_benchmark(
                settings,
                backends,
                operations=settings.benchmark_operations
                if args.operations is None
                else args.operations,
                concurrency=settings.benchmark_concurrency
                if args.concurrency is None
                else args.concurrency,
                warmup=settings.benchmark_warmup
                if args.warmup is None
                else args.warmup,
            )
        )


if __name__ == "__main__":
    main()
