from uuid import UUID

from pydantic import BaseModel, Field


class SetMovieRatingRequest(BaseModel):
    rating: int = Field(strict=True, ge=0, le=10)


class MovieRatingStatsResponse(BaseModel):
    movie_id: UUID
    ratings_count: int
    likes_count: int
    dislikes_count: int
    average_rating: float
