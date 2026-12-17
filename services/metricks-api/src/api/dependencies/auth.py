from typing import Annotated

from fastapi import Depends

from api.dependencies.request_id import RequestIdDependency
from api.schemas import AccessTokenClaims
from clients import AuthClientDependency
from core.exceptions import AuthError

from .security import AccessTokenClaimsDependency


class JWTBearer:
    """Dependency для проверки активности пользовательской сессии."""

    async def __call__(
        self,
        decoded_token: AccessTokenClaimsDependency,
        auth_client: AuthClientDependency,
        request_id: RequestIdDependency,
    ) -> AccessTokenClaims:
        is_active = await auth_client.verify_session(
            user_id=decoded_token.user_id,
            session_id=decoded_token.session_id,
            request_id=request_id,
        )

        if not is_active:
            raise AuthError("Сессия завершена.")

        return decoded_token


security_jwt = JWTBearer()

UserDependency = Annotated[
    AccessTokenClaims,
    Depends(security_jwt),
]
