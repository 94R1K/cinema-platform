from uuid import UUID

from clients import ContentClient
from core.repositories import BookmarksRepositoryABC
from core.services import BookmarksServiceABC
from models.mongo import MovieBookmarkDocument


class BookmarksService(BookmarksServiceABC):
    def __init__(
        self,
        *,
        repository: BookmarksRepositoryABC,
        content_client: ContentClient,
    ) -> None:
        self._repository = repository
        self._content_client = content_client

    async def add_film_bookmark(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> MovieBookmarkDocument:
        await self._content_client.ensure_movie_exists(movie_id)

        return await self._repository.add_film_bookmark(
            user_id=user_id,
            movie_id=movie_id,
        )

    async def get_user_bookmarks(
        self,
        *,
        user_id: UUID,
        limit: int,
        offset: int,
    ) -> list[MovieBookmarkDocument]:
        return await self._repository.get_user_bookmarks(
            user_id=user_id,
            limit=limit,
            offset=offset,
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
