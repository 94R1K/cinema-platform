from datetime import UTC, datetime
from typing import ClassVar
from uuid import UUID, uuid4

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel

from core.enums import ReviewVoteType


class MovieReviewDocument(Document):
    id: UUID = Field(default_factory=uuid4)  # type: ignore[assignment]

    user_id: UUID
    movie_id: UUID

    text: str = Field(min_length=1, max_length=10_000)

    published_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    modified: datetime = Field(default_factory=lambda: datetime.now(UTC))

    likes_count: int = Field(default=0, ge=0)
    dislikes_count: int = Field(default=0, ge=0)

    class Settings:
        name = "movie_reviews"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel(
                [("user_id", ASCENDING), ("movie_id", ASCENDING)],
                unique=True,
                name="uq_user_movie_review",
            ),
            IndexModel(
                [("movie_id", ASCENDING), ("published_at", DESCENDING)],
                name="idx_movie_published",
            ),
            IndexModel(
                [("movie_id", ASCENDING), ("likes_count", DESCENDING)],
                name="idx_movie_likes",
            ),
            IndexModel(
                [("movie_id", ASCENDING), ("dislikes_count", DESCENDING)],
                name="idx_movie_dislikes",
            ),
        ]


class MovieReviewVoteDocument(Document):
    user_id: UUID
    review_id: UUID
    vote: ReviewVoteType

    created: datetime = Field(default_factory=lambda: datetime.now(UTC))
    modified: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "movie_review_votes"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel(
                [("user_id", ASCENDING), ("review_id", ASCENDING)],
                unique=True,
                name="uq_user_review_vote",
            ),
            IndexModel(
                [("review_id", ASCENDING), ("vote", ASCENDING)],
                name="idx_review_vote",
            ),
        ]
