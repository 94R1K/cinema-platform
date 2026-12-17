from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from core.dto import LimitOffsetParams
from core.enums import ReviewSortBy, ReviewVoteType, SortOrder
from core.types import ReviewText


class MovieReviewsParams(LimitOffsetParams):
    sort_by: ReviewSortBy = ReviewSortBy.PUBLISHED_AT
    sort_order: SortOrder = SortOrder.DESC


class CreateMovieReviewRequest(BaseModel):
    text: ReviewText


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
