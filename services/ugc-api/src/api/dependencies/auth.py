from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt
from jose.exceptions import JWTError
from pydantic import ValidationError

from core.config import settings
from core.exceptions import AuthError
from schemas import AccessTokenClaims


def decode_token(token: str) -> AccessTokenClaims | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_public_key,
            algorithms=[settings.jwt_algorithm],
        )
        return AccessTokenClaims.model_validate(payload)
    except (JWTError, ValidationError):
        return None


bearer_scheme = HTTPBearer()


class JWTBearer:
    """Dependency для извлечения и декодирования JWT."""

    async def __call__(
        self,
        credentials: Annotated[
            HTTPAuthorizationCredentials | None,
            Depends(bearer_scheme),
        ],
    ) -> AccessTokenClaims:
        if credentials is None:
            raise AuthError("Авторизация не выполнена.")

        decoded_token = decode_token(credentials.credentials)

        if decoded_token is None:
            raise AuthError("Недопустимый или просроченный токен.")

        return decoded_token


security_jwt = JWTBearer()

UserDependency = Annotated[AccessTokenClaims, Depends(security_jwt)]
