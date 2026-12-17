from typing import Annotated

from core.config import settings
from core.exceptions import AuthError, InvalidAccessTokenError
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import jwt
from jose.exceptions import JWTError
from pydantic import ValidationError

from api.schemas import AccessTokenClaims


bearer_scheme = HTTPBearer(auto_error=False)


def decode_token(token: str) -> AccessTokenClaims | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_public_key,
            algorithms=[settings.jwt_algorithm],
        )
        return AccessTokenClaims.model_validate(payload)
    except JWTError, ValidationError:
        return None


def get_access_token_claims(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> AccessTokenClaims:
    if credentials is None:
        raise AuthError("Авторизация не выполнена.")

    decoded_token = decode_token(credentials.credentials)

    if decoded_token is None:
        raise InvalidAccessTokenError("Недопустимый или просроченный токен.")

    return decoded_token


AccessTokenClaimsDependency = Annotated[
    AccessTokenClaims,
    Depends(get_access_token_claims),
]
