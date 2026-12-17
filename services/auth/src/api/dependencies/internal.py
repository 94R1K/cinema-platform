from secrets import compare_digest
from typing import Annotated

from core.config import settings
from core.exceptions import ForbiddenError
from fastapi import Depends
from fastapi.security import APIKeyHeader


internal_api_key_header = APIKeyHeader(
    name="X-Internal-API-Key",
    auto_error=False,
)


async def require_internal_api_key(
    api_key: Annotated[
        str | None,
        Depends(internal_api_key_header),
    ],
) -> None:
    expected_api_key = settings.internal_api_key.get_secret_value()

    if api_key is None or not compare_digest(api_key, expected_api_key):
        raise ForbiddenError("Forbidden")
