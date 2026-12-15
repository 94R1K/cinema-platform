from beanie import Document

from .bookmark import MovieBookmarkDocument
from .movie_rating import (
    MovieRatingDocument,
    MovieRatingStatsDocument,
)
from .movie_review import (
    MovieReviewDocument,
    MovieReviewVoteDocument,
)

MONGO_DOCUMENTS: list[type[Document]] = [
    MovieRatingDocument,
    MovieRatingStatsDocument,
    MovieBookmarkDocument,
    MovieReviewDocument,
    MovieReviewVoteDocument,
]

__all__ = (
    "MONGO_DOCUMENTS",
    "MovieBookmarkDocument",
    "MovieRatingDocument",
    "MovieRatingStatsDocument",
    "MovieReviewDocument",
    "MovieReviewVoteDocument",
)
