from typing import Annotated

from fastapi import Depends

from core.repositories import (
    BookmarksRepositoryABC,
    MovieRatingsRepositoryABC,
    MovieReviewsRepositoryABC,
)
from database import MongoClientDependency

from .bookmarks import BookmarksRepository
from .movie_ratings import MovieRatingsRepository
from .movie_reviews import MovieReviewsRepository


def get_bookmarks_repository() -> BookmarksRepositoryABC:
    return BookmarksRepository()


def get_movie_ratings_repository(
    mongo_client: MongoClientDependency,
) -> MovieRatingsRepositoryABC:
    return MovieRatingsRepository(
        mongo_client=mongo_client,
    )


def get_movie_reviews_repository(
    mongo_client: MongoClientDependency,
) -> MovieReviewsRepositoryABC:
    return MovieReviewsRepository(
        mongo_client=mongo_client,
    )


BookmarksRepositoryDependency = Annotated[
    BookmarksRepositoryABC, Depends(get_bookmarks_repository)
]

MovieRatingsRepositoryDependency = Annotated[
    MovieRatingsRepositoryABC, Depends(get_movie_ratings_repository)
]

MovieReviewsRepositoryDependency = Annotated[
    MovieReviewsRepositoryABC, Depends(get_movie_reviews_repository)
]
