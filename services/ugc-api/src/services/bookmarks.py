from uuid import UUID

from core.repositories import BookmarksRepositoryABC
from core.services import BookmarksServiceABC
from models.mongo import MovieBookmarkDocument


class BookmarksService(BookmarksServiceABC):
    def __init__(
        self,
        *,
        repository: BookmarksRepositoryABC,
    ) -> None:
        self._repository = repository

    async def add_film_bookmark(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> MovieBookmarkDocument:
        return await self._repository.add_film_bookmark(
            user_id=user_id,
            movie_id=movie_id,
        )

    async def get_user_bookmarks(
        self,
        *,
        user_id: UUID,
    ) -> list[MovieBookmarkDocument]:
        return await self._repository.get_user_bookmarks(
            user_id=user_id,
        )

    async def delete_film_bookmark(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> None:
        await self._repository.delete_film_bookmark(
            user_id=user_id,
            movie_id=movie_id,
        )
