from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from models.mongo import MovieRatingStatsDocument


class MovieRatingsRepositoryABC(ABC):
    @abstractmethod
    async def set_movie_rating(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
        rating: int,
    ) -> None:
        """Добавить или изменить оценку фильма."""

    @abstractmethod
    async def delete_movie_rating(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> None:
        """Удалить оценку фильма."""

    @abstractmethod
    async def get_movie_rating_stats(
        self,
        *,
        movie_id: UUID,
    ) -> MovieRatingStatsDocument | None:
        """Получить статистику оценок фильма."""
