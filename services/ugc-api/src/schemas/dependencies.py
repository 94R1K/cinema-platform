from typing import Annotated

from fastapi import Query

from .movie_review import MovieReviewsParams

MovieReviewsParamsDependency = Annotated[
    MovieReviewsParams,
    Query(),
]
