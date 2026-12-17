from typing import Annotated

from fastapi import Depends, Request

from .auth import AuthClient
from .content import ContentClient


def get_auth_client(request: Request) -> AuthClient:
    return request.app.state.auth_client


def get_content_client(request: Request) -> ContentClient:
    return request.app.state.content_client


AuthClientDependency = Annotated[
    AuthClient,
    Depends(get_auth_client),
]

ContentClientDependency = Annotated[
    ContentClient,
    Depends(get_content_client),
]
