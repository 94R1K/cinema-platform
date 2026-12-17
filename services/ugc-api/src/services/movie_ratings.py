from uuid import UUID

from clients import ContentClient
from core.repositories import MovieRatingsRepositoryABC
from core.services import MovieRatingsServiceABC
from models.mongo import MovieRatingStatsDocument


class MovieRatingsService(MovieRatingsServiceABC):
    def __init__(
        self,
        *,
        repository: MovieRatingsRepositoryABC,
        content_client: ContentClient,
    ) -> None:
        self._repository = repository
        self._content_client = content_client

    async def set_movie_rating(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
        rating: int,
    ) -> None:
        await self._content_client.ensure_movie_exists(movie_id)

        await self._repository.set_movie_rating(
            user_id=user_id,
            movie_id=movie_id,
            rating=rating,
        )

    async def delete_movie_rating(
        self,
        *,
        user_id: UUID,
        movie_id: UUID,
    ) -> None:
        await self._repository.delete_movie_rating(
            user_id=user_id,
            movie_id=movie_id,
        )

    async def get_movie_rating_stats(
        self,
        *,
        movie_id: UUID,
    ) -> MovieRatingStatsDocument | None:
        return await self._repository.get_movie_rating_stats(
            movie_id=movie_id,
        )
