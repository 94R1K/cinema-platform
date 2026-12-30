import contextlib
import string

from core.config import settings
from core.exceptions import ConflictError, NotFoundError
from core.repositories.short_link import ShortLinkRepositoriesABC
from core.schemas import ShortLink
from core.services.short_link import ShortLinkServiceABC
from nanoid import generate


ALPHABET = string.ascii_letters + string.digits


class ShortLinkService(ShortLinkServiceABC):
    def __init__(self, repositories: ShortLinkRepositoriesABC):
        self._repositories = repositories

    def _build_short_url(self, code: str) -> str:
        return f"{settings.short_link_base_url.rstrip('/')}/{code}"

    async def _generate_free_code(self) -> str:
        for _ in range(5):
            code = generate(ALPHABET, size=8)
            try:
                await self.get_full_link_by_code(code)
            except NotFoundError:
                return code
        raise ConflictError("Не удалось сгенерировать свободный код")

    async def get_full_link_by_code(self, code: str) -> str:
        return await self._repositories.get_full_link_by_code(code)

    async def create_short_code(self, full_url: str) -> ShortLink:
        with contextlib.suppress(NotFoundError):
            existing = await self._repositories.get_short_link_by_full_url(full_url)
            short_url = self._build_short_url(existing.code)
            return ShortLink(short_url=short_url)

        for _ in range(5):
            code = await self._generate_free_code()
            try:
                short_link_from_db = await self._repositories.create_short_link(
                    full_url, code
                )
                short_url = self._build_short_url(short_link_from_db.code)
                return ShortLink(short_url=short_url)
            except ConflictError:
                continue
        raise ConflictError("Не удалось создать короткую ссылку")
