from typing import Annotated

from fastapi import Depends

from core.services import (
    BookmarksServiceABC,
    MovieRatingsServiceABC,
    MovieReviewsServiceABC,
)
from repositories import (
    BookmarksRepositoryDependency,
    MovieRatingsRepositoryDependency,
    MovieReviewsRepositoryDependency,
)

from .bookmarks import BookmarksService
from .movie_ratings import MovieRatingsService
from .movie_reviews import MovieReviewsService


def get_bookmarks_service(
    repository: BookmarksRepositoryDependency,
) -> BookmarksServiceABC:
    return BookmarksService(repository=repository)


def get_movie_ratings_service(
    repository: MovieRatingsRepositoryDependency,
) -> MovieRatingsServiceABC:
    return MovieRatingsService(repository=repository)


def get_movie_reviews_service(
    repository: MovieReviewsRepositoryDependency,
) -> MovieReviewsServiceABC:
    return MovieReviewsService(repository=repository)


BookmarksServiceDependency = Annotated[
    BookmarksServiceABC,
    Depends(get_bookmarks_service),
]

MovieRatingsServiceDependency = Annotated[
    MovieRatingsServiceABC,
    Depends(get_movie_ratings_service),
]

MovieReviewsServiceDependency = Annotated[
    MovieReviewsServiceABC,
    Depends(get_movie_reviews_service),
]
