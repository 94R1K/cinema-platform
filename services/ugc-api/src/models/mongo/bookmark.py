from datetime import UTC, datetime
from typing import ClassVar
from uuid import UUID

from beanie import Document
from pydantic import Field
from pymongo import ASCENDING, DESCENDING, IndexModel


class MovieBookmarkDocument(Document):
    user_id: UUID
    movie_id: UUID

    created: datetime = Field(default_factory=lambda: datetime.now(UTC))
    modified: datetime = Field(default_factory=lambda: datetime.now(UTC))

    class Settings:
        name = "movie_bookmarks"
        indexes: ClassVar[list[IndexModel]] = [
            IndexModel(
                [("user_id", ASCENDING), ("movie_id", ASCENDING)],
                unique=True,
                name="uq_user_movie_bookmark",
            ),
            IndexModel(
                [
                    ("user_id", ASCENDING),
                    ("created", DESCENDING),
                    ("_id", ASCENDING),
                ],
                name="idx_user_created_id",
            ),
        ]
