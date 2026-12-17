from typing import Annotated

from fastapi import Depends

from clients import ContentClientDependency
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
    content_client: ContentClientDependency,
) -> BookmarksServiceABC:
    return BookmarksService(repository=repository, content_client=content_client)


def get_movie_ratings_service(
    repository: MovieRatingsRepositoryDependency,
    content_client: ContentClientDependency,
) -> MovieRatingsServiceABC:
    return MovieRatingsService(repository=repository, content_client=content_client)


def get_movie_reviews_service(
    repository: MovieReviewsRepositoryDependency,
    content_client: ContentClientDependency,
) -> MovieReviewsServiceABC:
    return MovieReviewsService(repository=repository, content_client=content_client)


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
