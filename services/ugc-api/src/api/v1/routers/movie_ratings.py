from uuid import UUID

from fastapi import APIRouter, status

from api.dependencies import UserDependency
from schemas import MovieRatingStatsResponse, SetMovieRatingRequest
from services import MovieRatingsServiceDependency

movie_ratings_router = APIRouter(
    prefix="/movies/{movie_id}/ratings",
    tags=["movie-ratings"],
)


@movie_ratings_router.get(
    "/stats",
    response_model=MovieRatingStatsResponse,
)
async def get_movie_rating_stats(
    movie_id: UUID,
    service: MovieRatingsServiceDependency,
) -> MovieRatingStatsResponse:
    stats = await service.get_movie_rating_stats(
        movie_id=movie_id,
    )

    return MovieRatingStatsResponse(
        movie_id=movie_id,
        ratings_count=stats.ratings_count if stats else 0,
        likes_count=stats.likes_count if stats else 0,
        dislikes_count=stats.dislikes_count if stats else 0,
        average_rating=stats.average_rating if stats else 0.0,
    )


@movie_ratings_router.put(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def set_movie_rating(
    movie_id: UUID,
    rating_data: SetMovieRatingRequest,
    service: MovieRatingsServiceDependency,
    user: UserDependency,
) -> None:
    await service.set_movie_rating(
        user_id=user.user_id,
        movie_id=movie_id,
        rating=rating_data.rating,
    )


@movie_ratings_router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_movie_rating(
    movie_id: UUID,
    service: MovieRatingsServiceDependency,
    user: UserDependency,
) -> None:
    await service.delete_movie_rating(
        user_id=user.user_id,
        movie_id=movie_id,
    )
