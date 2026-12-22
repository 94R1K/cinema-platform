from typing import Annotated
from uuid import UUID

from api.dependencies import (
    CurrentUserDependency,
    require_endpoint_user_rate_limit,
    require_internal_api_key,
)
from core.dto import LimitOffsetParams
from fastapi import APIRouter, Depends, Query
from schemas import LoginHistoryRead, UserProfile, UserRead, UserUpdate
from services import UserServiceDependency

from .rate_limits import (
    USER_LOGIN_HISTORY_ENDPOINT_USER_LIMIT,
    USER_UPDATE_ME_ENDPOINT_USER_LIMIT,
)


users_router = APIRouter(prefix="/api/v1/users", tags=["users"])
internal_users_router = APIRouter(
    prefix="/internal/v1/users",
    dependencies=[Depends(require_internal_api_key)],
    include_in_schema=False,
)


@internal_users_router.get("/{user_id}/profile", response_model=UserProfile)
async def get_profile(user_id: UUID, service: UserServiceDependency) -> UserProfile:
    """Вернуть доступные внутренним сервисам поля профиля активного пользователя."""
    user = await service.get_user_by_id(user_id=user_id)
    return UserProfile.model_validate(user)


@users_router.get(
    "/me/login-history",
    response_model=list[LoginHistoryRead],
    summary="История входов пользователя",
    dependencies=[
        Depends(
            require_endpoint_user_rate_limit(
                endpoint_limit=USER_LOGIN_HISTORY_ENDPOINT_USER_LIMIT.limit,
                endpoint_window=USER_LOGIN_HISTORY_ENDPOINT_USER_LIMIT.window,
            )
        ),
    ],
)
async def get_my_login_history(
    user: CurrentUserDependency,
    params: Annotated[LimitOffsetParams, Query()],
    service: UserServiceDependency,
) -> list[LoginHistoryRead]:
    return await service.get_login_history_by_user_id(user.id, params)


@users_router.patch(
    "/me",
    response_model=UserRead,
    summary="Изменение личных данных",
    dependencies=[
        Depends(
            require_endpoint_user_rate_limit(
                endpoint_limit=USER_UPDATE_ME_ENDPOINT_USER_LIMIT.limit,
                endpoint_window=USER_UPDATE_ME_ENDPOINT_USER_LIMIT.window,
            )
        ),
    ],
)
async def update_me(
    updated_data: UserUpdate,
    user: CurrentUserDependency,
    service: UserServiceDependency,
) -> UserRead:
    return await service.update_me(user.id, updated_data)
