from fastapi import APIRouter

from .routers.bookmarks import bookmarks_router
from .routers.movie_ratings import movie_ratings_router
from .routers.movie_review_votes import movie_review_votes_router
from .routers.movie_reviews import movie_reviews_router

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(bookmarks_router)
api_v1_router.include_router(movie_ratings_router)
api_v1_router.include_router(movie_review_votes_router)
api_v1_router.include_router(movie_reviews_router)
