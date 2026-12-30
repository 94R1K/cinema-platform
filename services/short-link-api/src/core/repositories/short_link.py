from abc import ABC, abstractmethod

from core.schemas import ShortLinkSchema


class ShortLinkRepositoriesABC(ABC):
    @abstractmethod
    async def get_full_link_by_code(self, code: str) -> str:
        """Получение полной ссылки по короткому коду"""

    @abstractmethod
    async def create_short_link(self, full_url: str, code: str) -> ShortLinkSchema:
        """Создание короткой сслыки"""

    @abstractmethod
    async def get_short_link_by_full_url(self, full_url: str) -> ShortLinkSchema:
        """Получение короткой ссылки по полной ссылке"""
