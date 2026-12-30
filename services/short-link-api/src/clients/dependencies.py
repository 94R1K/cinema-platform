from typing import Annotated

from fastapi import Depends, Request

from .auth import AuthClient


def get_auth_client(request: Request) -> AuthClient:
    return request.app.state.auth_client


AuthClientDependency = Annotated[
    AuthClient,
    Depends(get_auth_client),
]
