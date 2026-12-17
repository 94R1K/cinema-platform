from typing import Annotated
from uuid import uuid4

from fastapi import Depends, Request


def get_request_id(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)

    if request_id is not None:
        return str(request_id)

    return request.headers.get("X-Request-Id") or str(uuid4())


RequestIdDependency = Annotated[
    str,
    Depends(get_request_id),
]
