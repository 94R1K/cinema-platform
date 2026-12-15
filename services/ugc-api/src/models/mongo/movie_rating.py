from datetime import UTC, datetime
from typing import ClassVar
from uuid import UUID

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class MovieRatingDocument(Document):
    user_id: UUID
    movie_id: UUID
    review_id: UUID | None = None
    rating: int = Field(strict=True, ge=0, le=10)

    created: datetime = Field(default_factory=lambda: datetime.now(UTC))
    modified: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "movie_ratings"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel(
                [("user_id", ASCENDING), ("movie_id", ASCENDING)],
                unique=True,
                name="uq_user_movie_rating",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("modified", DESCENDING)],
                name="idx_user_modified",
            ),
            IndexModel(
                [("movie_id", ASCENDING), ("rating", DESCENDING)],
                name="idx_movie_rating",
            ),
            IndexModel(
                [("review_id", ASCENDING)],
                sparse=True,
                name="idx_review",
            ),
        ]


class MovieRatingStatsDocument(Document):
    id: UUID  # type: ignore[assignment]

    ratings_count: int = Field(default=0, ge=0)
    rating_sum: int = Field(default=0, ge=0)

    likes_count: int = Field(default=0, ge=0)
    dislikes_count: int = Field(default=0, ge=0)

    average_rating: float = Field(default=0.0, ge=0, le=10)

    created: datetime = Field(default_factory=lambda: datetime.now(UTC))
    modified: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "movie_rating_stats"
