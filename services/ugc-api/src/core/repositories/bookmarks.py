from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING
from uuid import UUID

if TYPE_CHECKING:
    from models.mongo import MovieBookmarkDocument


class BookmarksRepositoryABC(ABC):
    @abstractmethod
    async def add_film_bookmark(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> MovieBookmarkDocument:
        """Добавить фильм в закладки."""

    @abstractmethod
    async def get_user_bookmarks(
        self,
        *,
        user_id: UUID,
        limit: int,
        offset: int,
    ) -> list[MovieBookmarkDocument]:
        """Получить все закладки пользователя."""

    @abstractmethod
    async def delete_film_bookmark(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> None:
        """Удалить фильм из закладок."""
