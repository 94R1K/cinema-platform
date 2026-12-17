from uuid import UUID

from httpx import AsyncClient, HTTPStatusError, RequestError, TimeoutException, codes

from core.exceptions import ContentServiceUnavailableError, NotFoundError


class ContentClient:
    def __init__(
        self,
        *,
        base_url: str,
        client: AsyncClient,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = client

    async def ensure_movie_exists(
        self,
        movie_id: UUID,
    ) -> None:
        try:
            response = await self._client.get(
                f"{self._base_url}/api/v1/films/{movie_id}/",
            )
        except TimeoutException as exc:
            raise ContentServiceUnavailableError(
                "Превышено время ожидания Content Service"
            ) from exc
        except RequestError as exc:
            raise ContentServiceUnavailableError(
                "Не удалось связаться с Content Service"
            ) from exc

        if response.status_code == codes.NOT_FOUND:
            raise NotFoundError("Фильм не найден")

        try:
            response.raise_for_status()
        except HTTPStatusError as exc:
            raise ContentServiceUnavailableError(
                "Content Service вернул ошибку"
            ) from exc
