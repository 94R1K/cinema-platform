from datetime import datetime
from typing import ClassVar, Literal

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class RatingDocument(Document):
    user_id: int
    movie_id: int
    rating: int = Field(ge=0, le=10)
    created_at: datetime
    updated_at: datetime

    class Settings:
        name = "ratings"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel(
                [("user_id", ASCENDING), ("movie_id", ASCENDING)],
                unique=True,
                name="uq_ratings_user_movie",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("updated_at", DESCENDING)],
                name="ix_ratings_user_updated",
            ),
            IndexModel(
                [("movie_id", ASCENDING), ("rating", ASCENDING)],
                name="ix_ratings_movie_rating",
            ),
        ]


class ReviewDocument(Document):
    id: int
    user_id: int
    movie_id: int
    body: str
    created_at: datetime
    updated_at: datetime

    class Settings:
        name = "reviews"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel(
                [("movie_id", ASCENDING), ("created_at", DESCENDING)],
                name="ix_reviews_movie_created",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("created_at", DESCENDING)],
                name="ix_reviews_user_created",
            ),
        ]


class ReviewVoteDocument(Document):
    user_id: int
    review_id: int
    vote: Literal[-1, 1]
    created_at: datetime
    updated_at: datetime

    class Settings:
        name = "review_votes"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel(
                [("user_id", ASCENDING), ("review_id", ASCENDING)],
                unique=True,
                name="uq_review_votes_user_review",
            ),
            IndexModel(
                [("review_id", ASCENDING), ("vote", ASCENDING)],
                name="ix_review_votes_review_vote",
            ),
        ]


class BookmarkDocument(Document):
    user_id: int
    movie_id: int
    created_at: datetime
    updated_at: datetime

    class Settings:
        name = "bookmarks"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel(
                [("user_id", ASCENDING), ("movie_id", ASCENDING)],
                unique=True,
                name="uq_bookmarks_user_movie",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("created_at", DESCENDING)],
                name="ix_bookmarks_user_created",
            ),
        ]


MONGO_DOCUMENTS = [
    RatingDocument,
    ReviewDocument,
    ReviewVoteDocument,
    BookmarkDocument,
]
