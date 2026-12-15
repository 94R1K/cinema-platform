from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status

from api.dependencies import UserDependency
from core.enums import ReviewSortBy, SortOrder
from schemas import (
    CreateMovieReviewRequest,
    MovieReviewResponse,
    MovieReviewsResponse,
)
from services import MovieReviewsServiceDependency

movie_reviews_router = APIRouter(
    prefix="/movies/{movie_id}/reviews",
    tags=["movie-reviews"],
)


@movie_reviews_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=MovieReviewResponse,
)
async def create_movie_review(
    movie_id: UUID,
    review_data: CreateMovieReviewRequest,
    service: MovieReviewsServiceDependency,
    user: UserDependency,
) -> MovieReviewResponse:
    review, rating = await service.create_movie_review(
        user_id=user.user_id,
        movie_id=movie_id,
        text=review_data.text,
    )

    return MovieReviewResponse(
        id=review.id,
        movie_id=review.movie_id,
        author_id=review.user_id,
        text=review.text,
        published_at=review.published_at,
        likes_count=review.likes_count,
        dislikes_count=review.dislikes_count,
        rating=rating,
    )


@movie_reviews_router.get(
    "",
    response_model=MovieReviewsResponse,
)
async def get_movie_reviews(
    movie_id: UUID,
    service: MovieReviewsServiceDependency,
    sort_by: Annotated[ReviewSortBy, Query()] = ReviewSortBy.PUBLISHED_AT,
    sort_order: Annotated[SortOrder, Query()] = SortOrder.DESC,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MovieReviewsResponse:
    items, total = await service.get_movie_reviews(
        movie_id=movie_id,
        sort_by=sort_by,
        sort_order=sort_order,
        limit=limit,
        offset=offset,
    )

    return MovieReviewsResponse(
        items=[MovieReviewResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
