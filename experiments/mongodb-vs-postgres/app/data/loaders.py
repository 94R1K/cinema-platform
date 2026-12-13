from collections.abc import Iterator
from time import perf_counter
from typing import Any

from sqlalchemy import insert, text

from app.data.generator import dataset_plan, iter_records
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

MONGO_MODELS = {
    "ratings": RatingDocument,
    "reviews": ReviewDocument,
    "review_votes": ReviewVoteDocument,
    "bookmarks": BookmarkDocument,
}
POSTGRES_MODELS = {
    "ratings": Rating,
    "reviews": Review,
    "review_votes": ReviewVote,
    "bookmarks": Bookmark,
}


def batches(
    items: Iterator[dict[str, Any]], batch_size: int
) -> Iterator[list[dict[str, Any]]]:
    batch: list[dict[str, Any]] = []
    for item in items:
        batch.append(item)
        if len(batch) >= batch_size:
            yield batch
            batch = []
    if batch:
        yield batch


async def load_mongodb(_database: MongoDatabase, settings: Settings) -> None:
    for kind, count in dataset_plan(settings):
        if count == 0:
            continue
        model = MONGO_MODELS[kind]
        inserted = 0
        started = perf_counter()
        for batch in batches(iter_records(kind, count, settings), settings.batch_size):
            documents = [model(**record) for record in batch]
            await model.insert_many(documents, ordered=False)
            inserted += len(batch)
            if inserted % max(settings.batch_size * 100, settings.batch_size) == 0:
                print(f"MongoDB {kind}: {inserted:,}/{count:,}")
        elapsed = perf_counter() - started
        print(f"MongoDB {kind}: inserted={inserted:,}, seconds={elapsed:.2f}")


async def load_postgres(database: PostgresDatabase, settings: Settings) -> None:
    for kind, count in dataset_plan(settings):
        if count == 0:
            continue
        model = POSTGRES_MODELS[kind]
        inserted = 0
        started = perf_counter()
        for batch in batches(iter_records(kind, count, settings), settings.batch_size):
            async with database.sessions.begin() as session:
                await session.execute(insert(model), batch)
            inserted += len(batch)
            if inserted % max(settings.batch_size * 100, settings.batch_size) == 0:
                print(f"PostgreSQL {kind}: {inserted:,}/{count:,}")
        elapsed = perf_counter() - started
        print(f"PostgreSQL {kind}: inserted={inserted:,}, seconds={elapsed:.2f}")

    async with database.engine.begin() as connection:
        await connection.execute(text("ANALYZE"))
