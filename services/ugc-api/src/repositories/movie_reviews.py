from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, TypeVar
from uuid import UUID

from pymongo import AsyncMongoClient
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.errors import DuplicateKeyError

from core.enums import ReviewSortBy, ReviewVoteType, SortOrder
from core.exceptions import ConflictError, NotFoundError
from core.repositories import MovieReviewsRepositoryABC
from models.mongo import (
    MovieRatingDocument,
    MovieReviewDocument,
    MovieReviewVoteDocument,
)

T = TypeVar("T")

TransactionCallback = Callable[
    [AsyncClientSession],
    Awaitable[T],
]


class MovieReviewsRepository(MovieReviewsRepositoryABC):
    def __init__(
        self,
        *,
        mongo_client: AsyncMongoClient,
    ) -> None:
        self._mongo_client = mongo_client

    async def _run_transaction(
        self,
        callback: TransactionCallback[T],
    ) -> T:
        # Повтор нужен, в частности, при гонке двух запросов,
        # одновременно создающих голос с одинаковым уникальным ключом.
        for attempt in range(2):
            try:
                async with self._mongo_client.start_session() as session:
                    return await session.with_transaction(callback)
            except DuplicateKeyError:
                if attempt == 1:
                    raise

        raise RuntimeError("Transaction could not be completed")

    async def create_movie_review(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
        text: str,
    ) -> tuple[MovieReviewDocument, int | None]:
        now = datetime.now(UTC)

        async def transaction(
            session: AsyncClientSession,
        ) -> tuple[MovieReviewDocument, int | None]:
            review = MovieReviewDocument(
                user_id=user_id,
                movie_id=movie_id,
                text=text,
                published_at=now,
                modified=now,
            )
            await review.insert(session=session)

            # Если пользователь уже оценил фильм,
            # связываем оценку с созданной рецензией.
            rating = await MovieRatingDocument.find_one(
                MovieRatingDocument.user_id == user_id,
                MovieRatingDocument.movie_id == movie_id,
                session=session,
            )

            rating_value = None

            if rating is not None:
                rating_value = rating.rating

                await rating.set(
                    {
                        MovieRatingDocument.review_id: review.id,
                        MovieRatingDocument.modified: now,
                    },
                    session=session,
                )

            return review, rating_value

        try:
            return await self._run_transaction(transaction)
        except DuplicateKeyError as exc:
            raise ConflictError("У вас уже есть рецензия на этот фильм") from exc

    async def get_movie_reviews(
        self,
        *,
        movie_id: UUID,
        sort_by: ReviewSortBy,
        sort_order: SortOrder,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, Any]], int]:
        total = await MovieReviewDocument.find(
            MovieReviewDocument.movie_id == movie_id,
        ).count()

        sort_fields = {
            ReviewSortBy.PUBLISHED_AT: "published_at",
            ReviewSortBy.LIKES_COUNT: "likes_count",
            ReviewSortBy.DISLIKES_COUNT: "dislikes_count",
            ReviewSortBy.RATING: "rating",
        }

        sort_field = sort_fields[sort_by]
        direction = 1 if sort_order == SortOrder.ASC else -1

        sort_spec = {sort_field: direction}

        # При одинаковом значении основного поля
        # сначала показываем более новые рецензии.
        if sort_field != "published_at":
            sort_spec["published_at"] = -1

        sort_spec["_id"] = 1

        pipeline = [
            {
                "$match": {
                    "movie_id": movie_id,
                }
            },
            {
                "$lookup": {
                    "from": "movie_ratings",
                    "localField": "_id",
                    "foreignField": "review_id",
                    "as": "rating_document",
                }
            },
            {
                "$unwind": {
                    "path": "$rating_document",
                    "preserveNullAndEmptyArrays": True,
                }
            },
            {
                "$set": {
                    "rating": "$rating_document.rating",
                }
            },
            {
                "$sort": sort_spec,
            },
            {
                "$skip": offset,
            },
            {
                "$limit": limit,
            },
            {
                "$project": {
                    "_id": 0,
                    "id": "$_id",
                    "movie_id": 1,
                    "author_id": "$user_id",
                    "text": 1,
                    "published_at": 1,
                    "likes_count": 1,
                    "dislikes_count": 1,
                    "rating": 1,
                }
            },
        ]

        items = await MovieReviewDocument.aggregate(
            pipeline,
        ).to_list()

        return items, total

    async def set_review_vote(
        self,
        *,
        user_id: UUID,
        review_id: UUID,
        vote: ReviewVoteType,
    ) -> None:
        now = datetime.now(UTC)

        async def transaction(session: AsyncClientSession) -> None:
            review = await MovieReviewDocument.find_one(
                MovieReviewDocument.id == review_id,
                session=session,
            )

            if review is None:
                raise NotFoundError("Рецензия не найдена")

            existing_vote = await MovieReviewVoteDocument.find_one(
                MovieReviewVoteDocument.user_id == user_id,
                MovieReviewVoteDocument.review_id == review_id,
                session=session,
            )

            if existing_vote is None:
                await MovieReviewVoteDocument(
                    user_id=user_id,
                    review_id=review_id,
                    vote=vote,
                    created=now,
                    modified=now,
                ).insert(session=session)

                likes_delta = int(vote == ReviewVoteType.LIKE)
                dislikes_delta = int(vote == ReviewVoteType.DISLIKE)

            else:
                old_vote = existing_vote.vote

                if old_vote == vote:
                    return

                await existing_vote.set(
                    {
                        MovieReviewVoteDocument.vote: vote,
                        MovieReviewVoteDocument.modified: now,
                    },
                    session=session,
                )

                likes_delta = int(vote == ReviewVoteType.LIKE) - int(
                    old_vote == ReviewVoteType.LIKE
                )
                dislikes_delta = int(vote == ReviewVoteType.DISLIKE) - int(
                    old_vote == ReviewVoteType.DISLIKE
                )

            new_likes_count = review.likes_count + likes_delta
            new_dislikes_count = review.dislikes_count + dislikes_delta

            if new_likes_count < 0 or new_dislikes_count < 0:
                raise RuntimeError(f"Inconsistent vote counters for review {review_id}")

            await review.set(
                {
                    MovieReviewDocument.likes_count: new_likes_count,
                    MovieReviewDocument.dislikes_count: new_dislikes_count,
                },
                session=session,
            )

        await self._run_transaction(transaction)

    async def delete_review_vote(
        self,
        *,
        user_id: UUID,
        review_id: UUID,
    ) -> None:
        async def transaction(session: AsyncClientSession) -> None:
            review = await MovieReviewDocument.find_one(
                MovieReviewDocument.id == review_id,
                session=session,
            )

            if review is None:
                raise NotFoundError("Рецензия не найдена")

            existing_vote = await MovieReviewVoteDocument.find_one(
                MovieReviewVoteDocument.user_id == user_id,
                MovieReviewVoteDocument.review_id == review_id,
                session=session,
            )

            if existing_vote is None:
                raise NotFoundError("Голос не найден")

            await existing_vote.delete(session=session)

            likes_delta = int(existing_vote.vote == ReviewVoteType.LIKE)
            dislikes_delta = int(existing_vote.vote == ReviewVoteType.DISLIKE)

            await review.set(
                {
                    MovieReviewDocument.likes_count: (review.likes_count - likes_delta),
                    MovieReviewDocument.dislikes_count: (
                        review.dislikes_count - dislikes_delta
                    ),
                },
                session=session,
            )

        await self._run_transaction(transaction)
