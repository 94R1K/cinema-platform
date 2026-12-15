from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from uuid import UUID

from pymongo import AsyncMongoClient
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.errors import DuplicateKeyError

from core.exceptions import NotFoundError
from core.repositories import MovieRatingsRepositoryABC
from models.mongo import (
    MovieRatingDocument,
    MovieRatingStatsDocument,
    MovieReviewDocument,
)

TransactionCallback = Callable[
    [AsyncClientSession],
    Awaitable[None],
]


class MovieRatingsRepository(MovieRatingsRepositoryABC):
    def __init__(
        self,
        *,
        mongo_client: AsyncMongoClient,
    ) -> None:
        self._mongo_client = mongo_client

    async def _run_transaction(
        self,
        callback: TransactionCallback,
    ) -> None:
        for attempt in range(3):
            try:
                async with self._mongo_client.start_session() as session:
                    await session.with_transaction(callback)
                return
            except DuplicateKeyError:
                if attempt == 2:
                    raise

    async def _aggregate_movie_stats(
        self,
        *,
        movie_id: UUID,
        session: AsyncClientSession | None = None,
    ) -> dict | None:
        pipeline = [
            {
                "$group": {
                    "_id": None,
                    "ratings_count": {"$sum": 1},
                    "rating_sum": {"$sum": "$rating"},
                    "likes_count": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$rating", 10]},
                                1,
                                0,
                            ]
                        }
                    },
                    "dislikes_count": {
                        "$sum": {
                            "$cond": [
                                {"$eq": ["$rating", 0]},
                                1,
                                0,
                            ]
                        }
                    },
                }
            }
        ]

        result = (
            await MovieRatingDocument.find(
                MovieRatingDocument.movie_id == movie_id,
            )
            .aggregate(
                pipeline,
                session=session,
            )
            .to_list()
        )

        return result[0] if result else None

    async def _rebuild_movie_stats(
        self,
        *,
        movie_id: UUID,
        session: AsyncClientSession,
    ) -> None:
        aggregation = await self._aggregate_movie_stats(
            movie_id=movie_id,
            session=session,
        )

        if aggregation is None:
            return

        now = datetime.now(UTC)
        ratings_count = aggregation["ratings_count"]
        rating_sum = aggregation["rating_sum"]

        stats = MovieRatingStatsDocument(
            id=movie_id,
            ratings_count=ratings_count,
            rating_sum=rating_sum,
            likes_count=aggregation["likes_count"],
            dislikes_count=aggregation["dislikes_count"],
            average_rating=rating_sum / ratings_count,
            created=now,
            modified=now,
        )

        await stats.insert(session=session)

    async def _apply_stats_delta(
        self,
        *,
        movie_id: UUID,
        count_delta: int,
        sum_delta: int,
        likes_delta: int,
        dislikes_delta: int,
        session: AsyncClientSession,
    ) -> None:
        stats = await MovieRatingStatsDocument.find_one(
            MovieRatingStatsDocument.id == movie_id,
            session=session,
        )

        if stats is None:
            await self._rebuild_movie_stats(
                movie_id=movie_id,
                session=session,
            )
            return

        new_count = stats.ratings_count + count_delta
        new_sum = stats.rating_sum + sum_delta
        new_likes_count = stats.likes_count + likes_delta
        new_dislikes_count = stats.dislikes_count + dislikes_delta

        if (
            new_count < 0
            or new_sum < 0
            or new_likes_count < 0
            or new_dislikes_count < 0
        ):
            raise RuntimeError(f"Inconsistent rating statistics for movie {movie_id}")

        await stats.set(
            {
                MovieRatingStatsDocument.ratings_count: new_count,
                MovieRatingStatsDocument.rating_sum: new_sum,
                MovieRatingStatsDocument.likes_count: new_likes_count,
                MovieRatingStatsDocument.dislikes_count: new_dislikes_count,
                MovieRatingStatsDocument.average_rating: (
                    new_sum / new_count if new_count else 0.0
                ),
                MovieRatingStatsDocument.modified: datetime.now(UTC),
            },
            session=session,
        )

    async def set_movie_rating(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
        rating: int,
    ) -> None:
        now = datetime.now(UTC)

        async def transaction(session: AsyncClientSession) -> None:
            # Ищем рецензию текущего пользователя к этому фильму.
            review = await MovieReviewDocument.find_one(
                MovieReviewDocument.user_id == user_id,
                MovieReviewDocument.movie_id == movie_id,
                session=session,
            )

            review_id = review.id if review is not None else None

            # Ищем существующую оценку.
            existing = await MovieRatingDocument.find_one(
                MovieRatingDocument.user_id == user_id,
                MovieRatingDocument.movie_id == movie_id,
                session=session,
            )

            if existing is None:
                await MovieRatingDocument(
                    user_id=user_id,
                    movie_id=movie_id,
                    review_id=review_id,
                    rating=rating,
                    created=now,
                    modified=now,
                ).insert(session=session)

                count_delta = 1
                sum_delta = rating
                likes_delta = int(rating == 10)
                dislikes_delta = int(rating == 0)

            else:
                old_rating = existing.rating

                # Даже если оценка не изменилась, актуализируем связь
                # с рецензией, если она появилась или была удалена.
                if old_rating == rating and existing.review_id == review_id:
                    return

                await existing.set(
                    {
                        MovieRatingDocument.rating: rating,
                        MovieRatingDocument.review_id: review_id,
                        MovieRatingDocument.modified: now,
                    },
                    session=session,
                )

                count_delta = 0
                sum_delta = rating - old_rating
                likes_delta = int(rating == 10) - int(old_rating == 10)
                dislikes_delta = int(rating == 0) - int(old_rating == 0)

            await self._apply_stats_delta(
                movie_id=movie_id,
                count_delta=count_delta,
                sum_delta=sum_delta,
                likes_delta=likes_delta,
                dislikes_delta=dislikes_delta,
                session=session,
            )

        await self._run_transaction(transaction)

    async def delete_movie_rating(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> None:
        async def transaction(session: AsyncClientSession) -> None:
            existing = await MovieRatingDocument.find_one(
                MovieRatingDocument.user_id == user_id,
                MovieRatingDocument.movie_id == movie_id,
                session=session,
            )

            if existing is None:
                raise NotFoundError("Оценка фильма не найдена")

            old_rating = existing.rating

            await existing.delete(session=session)

            await self._apply_stats_delta(
                movie_id=movie_id,
                count_delta=-1,
                sum_delta=-old_rating,
                likes_delta=-int(old_rating == 10),
                dislikes_delta=-int(old_rating == 0),
                session=session,
            )

        await self._run_transaction(transaction)

    async def get_movie_rating_stats(
        self,
        *,
        movie_id: UUID,
    ) -> MovieRatingStatsDocument | None:
        stats = await MovieRatingStatsDocument.find_one(
            MovieRatingStatsDocument.id == movie_id,
        )

        if stats is not None:
            return stats

        aggregation = await self._aggregate_movie_stats(
            movie_id=movie_id,
        )

        if aggregation is None:
            return None

        ratings_count = aggregation["ratings_count"]
        rating_sum = aggregation["rating_sum"]

        return MovieRatingStatsDocument(
            id=movie_id,
            ratings_count=ratings_count,
            rating_sum=rating_sum,
            likes_count=aggregation["likes_count"],
            dislikes_count=aggregation["dislikes_count"],
            average_rating=rating_sum / ratings_count,
        )
