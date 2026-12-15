from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from core.enums import ReviewVoteType


class CreateMovieReviewRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)


class ReviewVoteRequest(BaseModel):
    vote: ReviewVoteType


class MovieReviewResponse(BaseModel):
    id: UUID
    movie_id: UUID
    author_id: UUID
    text: str
    published_at: datetime
    likes_count: int
    dislikes_count: int
    rating: int | None = None


class MovieReviewsResponse(BaseModel):
    items: list[MovieReviewResponse]
    total: int
    limit: int
    offset: int
