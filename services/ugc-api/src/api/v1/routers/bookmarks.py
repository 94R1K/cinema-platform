from uuid import UUID

from fastapi import APIRouter, status

from api.dependencies import UserDependency
from core.dto import LimitOffsetParamsDependency
from schemas import BookmarkResponse, CreateBookmarkRequest
from services import BookmarksServiceDependency

bookmarks_router = APIRouter(
    prefix="/bookmarks",
    tags=["bookmarks"],
)


@bookmarks_router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=BookmarkResponse,
)
async def add_bookmark(
    bookmark_data: CreateBookmarkRequest,
    service: BookmarksServiceDependency,
    user: UserDependency,
) -> BookmarkResponse:
    bookmark = await service.add_film_bookmark(
        user_id=user.user_id,
        movie_id=bookmark_data.movie_id,
    )
    return BookmarkResponse.model_validate(bookmark)


@bookmarks_router.get(
    "",
    response_model=list[BookmarkResponse],
)
async def get_user_bookmarks(
    service: BookmarksServiceDependency,
    user: UserDependency,
    pagination: LimitOffsetParamsDependency,
) -> list[BookmarkResponse]:
    bookmarks = await service.get_user_bookmarks(
        user_id=user.user_id,
        limit=pagination.limit,
        offset=pagination.offset,
    )

    return [BookmarkResponse.model_validate(bookmark) for bookmark in bookmarks]


@bookmarks_router.delete(
    "/{movie_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_bookmark(
    movie_id: UUID,
    service: BookmarksServiceDependency,
    user: UserDependency,
) -> None:
    await service.delete_film_bookmark(
        user_id=user.user_id,
        movie_id=movie_id,
    )
