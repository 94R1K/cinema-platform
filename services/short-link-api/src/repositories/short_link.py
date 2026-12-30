from core.exceptions import ConflictError, NotFoundError
from core.repositories.short_link import ShortLinkRepositoriesABC
from core.schemas import ShortLinkSchema
from models.short_link import ShortLink
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


class ShortLinkRepositories(ShortLinkRepositoriesABC):
    def __init__(self, db: AsyncSession):
        self._session = db

    async def get_full_link_by_code(self, code: str) -> str:
        query = select(ShortLink).where(ShortLink.code == code)
        short_link = await self._session.scalar(query)
        if not short_link:
            raise NotFoundError(f"Короткая сслыка с {code} не найдена")

        return short_link.full_url

    async def create_short_link(self, full_url: str, code: str) -> ShortLinkSchema:
        short_link = ShortLink(
            code=code,
            full_url=full_url,
        )
        self._session.add(short_link)
        try:
            await self._session.commit()
            await self._session.refresh(short_link)
        except IntegrityError as exc:
            await self._session.rollback()
            raise ConflictError(
                f"Короткая ссылка с кодом {code} уже существует"
            ) from exc

        return ShortLinkSchema.model_validate(short_link)

    async def get_short_link_by_full_url(self, full_url: str) -> ShortLinkSchema:
        query = select(ShortLink).where(ShortLink.full_url == full_url)
        short_link = await self._session.scalar(query)
        if not short_link:
            raise NotFoundError(f"Короткая сслыка с {full_url} не найдена")

        return ShortLinkSchema.model_validate(short_link)
