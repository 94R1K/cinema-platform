from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any
from uuid import UUID

from core.enums import ReviewSortBy, ReviewVoteType, SortOrder

if TYPE_CHECKING:
    from models.mongo import MovieReviewDocument


class MovieReviewsRepositoryABC(ABC):
    @abstractmethod
    async def create_movie_review(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
        text: str,
    ) -> tuple[MovieReviewDocument, int | None]:
        """Создать рецензию."""

    @abstractmethod
    async def get_movie_reviews(
        self,
        *,
        movie_id: UUID,
        sort_by: ReviewSortBy,
        sort_order: SortOrder,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, Any]], int]:
        """Получить список рецензий."""

    @abstractmethod
    async def set_review_vote(
        self,
        *,
        user_id: UUID,
        review_id: UUID,
        vote: ReviewVoteType,
    ) -> None:
        """Добавить или изменить голос за рецензию."""

    @abstractmethod
    async def delete_review_vote(
        self,
        *,
        user_id: UUID,
        review_id: UUID,
    ) -> None:
        """Удалить голос за рецензию."""
