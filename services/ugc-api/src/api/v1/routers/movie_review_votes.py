from uuid import UUID

from fastapi import APIRouter, status

from api.dependencies import UserDependency
from schemas import ReviewVoteRequest
from services import MovieReviewsServiceDependency

movie_review_votes_router = APIRouter(
    prefix="/movies/reviews/{review_id}/votes",
    tags=["movie-review-votes"],
)


@movie_review_votes_router.put(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def set_review_vote(
    review_id: UUID,
    vote_data: ReviewVoteRequest,
    service: MovieReviewsServiceDependency,
    user: UserDependency,
) -> None:
    await service.set_review_vote(
        user_id=user.user_id,
        review_id=review_id,
        vote=vote_data.vote,
    )


@movie_review_votes_router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_review_vote(
    review_id: UUID,
    service: MovieReviewsServiceDependency,
    user: UserDependency,
) -> None:
    await service.delete_review_vote(
        user_id=user.user_id,
        review_id=review_id,
    )
