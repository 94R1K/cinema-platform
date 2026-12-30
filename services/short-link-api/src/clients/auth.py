import logging
from uuid import UUID

from httpx import AsyncClient, RequestError
from src.core.exceptions import AuthServiceUnavailableError


logger = logging.getLogger(__name__)


class AuthClient:
    def __init__(
        self,
        *,
        base_url: str,
        client: AsyncClient,
        api_key: str,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = client
        self._api_key = api_key

    async def verify_session(
        self,
        *,
        user_id: UUID,
        session_id: UUID,
        request_id: str,
    ) -> bool:
        try:
            response = await self._client.post(
                f"{self._base_url}/api/v1/auth/session-verify",
                headers={
                    "X-Request-Id": request_id,
                    "X-Internal-API-Key": self._api_key,
                },
                json={
                    "user_id": str(user_id),
                    "session_id": str(session_id),
                },
            )

        except RequestError as exc:
            raise AuthServiceUnavailableError("Auth Service is unavailable.") from exc

        if response.status_code == 204:
            return True

        if response.status_code == 401:
            return False

        raise AuthServiceUnavailableError(
            f"Unexpected response from Auth Service: {response.status_code}"
        )
