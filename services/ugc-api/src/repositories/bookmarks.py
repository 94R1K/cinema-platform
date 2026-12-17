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
        limit: int,
        offset: int,
    ) -> list[MovieBookmarkDocument]:
        return (
            await MovieBookmarkDocument.find_many(
                MovieBookmarkDocument.user_id == user_id,
                skip=offset,
                limit=limit,
            )
            .sort("-created", "_id")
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
