from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pymongo import AsyncMongoClient
from pymongo.asynchronous.client_session import AsyncClientSession
from pymongo.errors import DuplicateKeyError

from core.enums import ReviewSortBy, ReviewVoteType, SortOrder
from core.exceptions import ConflictError, NotFoundError
from core.repositories import MovieReviewsRepositoryABC
from models.mongo import MovieReviewDocument, MovieReviewVoteDocument

TransactionCallback = Callable[
    [AsyncClientSession],
    Awaitable[None],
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

    async def create_movie_review(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
        text: str,
    ) -> MovieReviewDocument:
        try:
            return await MovieReviewDocument(
                user_id=user_id,
                movie_id=movie_id,
                text=text,
            ).insert()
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
        total = await MovieReviewDocument.find_many(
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

        sort_spec: dict[str, int] = {
            sort_field: direction,
        }

        if sort_field != "published_at":
            sort_spec["published_at"] = -1

        # Дополнительная сортировка для стабильного порядка.
        sort_spec["_id"] = 1

        match_stage: dict[str, Any] = {
            "$match": {
                "movie_id": movie_id,
            }
        }

        pagination_stages: list[dict[str, Any]] = [
            {"$sort": sort_spec},
            {"$skip": offset},
            {"$limit": limit},
        ]

        lookup_stages: list[dict[str, Any]] = [
            {
                "$lookup": {
                    "from": "movie_ratings",
                    "let": {
                        "review_user_id": "$user_id",
                        "review_movie_id": "$movie_id",
                    },
                    "pipeline": [
                        {
                            "$match": {
                                "$expr": {
                                    "$and": [
                                        {
                                            "$eq": [
                                                "$user_id",
                                                "$$review_user_id",
                                            ]
                                        },
                                        {
                                            "$eq": [
                                                "$movie_id",
                                                "$$review_movie_id",
                                            ]
                                        },
                                    ]
                                }
                            }
                        },
                        {
                            "$project": {
                                "_id": 0,
                                "rating": 1,
                            }
                        },
                    ],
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
                    "rating": {
                        "$ifNull": [
                            "$rating_document.rating",
                            None,
                        ]
                    }
                }
            },
        ]

        project_stage: dict[str, Any] = {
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
        }

        pipeline: list[dict[str, Any]] = [
            match_stage,
        ]

        if sort_by == ReviewSortBy.RATING:
            # Для сортировки по оценке сначала необходимо
            # присоединить оценки всех рецензий.
            pipeline.extend(lookup_stages)
            pipeline.extend(pagination_stages)

        else:
            # Для остальных сортировок сначала выбираем страницу,
            # а затем присоединяем оценки только к выбранным рецензиям.
            pipeline.extend(pagination_stages)
            pipeline.extend(lookup_stages)

        pipeline.append(project_stage)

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

            new_likes_count = review.likes_count - likes_delta
            new_dislikes_count = review.dislikes_count - dislikes_delta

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
