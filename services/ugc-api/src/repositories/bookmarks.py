from uuid import UUID

from pymongo.errors import DuplicateKeyError

from core.exceptions import ConflictError, NotFoundError
from core.repositories import BookmarksRepositoryABC
from models.mongo import MovieBookmarkDocument


class BookmarksRepository(BookmarksRepositoryABC):
    async def add_film_bookmark(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> MovieBookmarkDocument:
        try:
            return await MovieBookmarkDocument(
                user_id=user_id,
                movie_id=movie_id,
            ).insert()
        except DuplicateKeyError as exc:
            raise ConflictError("Фильм уже добавлен в закладки") from exc

    async def get_user_bookmarks(
        self,
        *,
        user_id: UUID,
    ) -> list[MovieBookmarkDocument]:
        return (
            await MovieBookmarkDocument.find(
                MovieBookmarkDocument.user_id == user_id,
            )
            .sort("-created")
            .to_list()
        )

    async def delete_film_bookmark(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> None:
        result = await MovieBookmarkDocument.find_one(
            MovieBookmarkDocument.user_id == user_id,
            MovieBookmarkDocument.movie_id == movie_id,
        ).delete_one()

        if result is None or result.deleted_count == 0:
            raise NotFoundError("Закладка не найдена")
