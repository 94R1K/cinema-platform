from typing import Any
from uuid import UUID

from core.enums import ReviewSortBy, ReviewVoteType, SortOrder
from core.repositories import MovieReviewsRepositoryABC
from core.services import MovieReviewsServiceABC
from models.mongo import MovieReviewDocument


class MovieReviewsService(MovieReviewsServiceABC):
    def __init__(
        self,
        *,
        repository: MovieReviewsRepositoryABC,
    ) -> None:
        self._repository = repository

    async def create_movie_review(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
        text: str,
    ) -> tuple[MovieReviewDocument, int | None]:
        return await self._repository.create_movie_review(
            user_id=user_id,
            movie_id=movie_id,
            text=text,
        )

    async def get_movie_reviews(
        self,
        *,
        movie_id: UUID,
        sort_by: ReviewSortBy,
        sort_order: SortOrder,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, Any]], int]:
        return await self._repository.get_movie_reviews(
            movie_id=movie_id,
            sort_by=sort_by,
            sort_order=sort_order,
            limit=limit,
            offset=offset,
        )

    async def set_review_vote(
        self,
        *,
        user_id: UUID,
        review_id: UUID,
        vote: ReviewVoteType,
    ) -> None:
        await self._repository.set_review_vote(
            user_id=user_id,
            review_id=review_id,
            vote=vote,
        )

    async def delete_review_vote(
        self,
        *,
        user_id: UUID,
        review_id: UUID,
    ) -> None:
        await self._repository.delete_review_vote(
            user_id=user_id,
            review_id=review_id,
        )
