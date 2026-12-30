from abc import ABC, abstractmethod

from core.schemas import ShortLink


class ShortLinkServiceABC(ABC):
    @abstractmethod
    async def get_full_link_by_code(self, code: str) -> str:
        """Получение полной ссылки по короткому коду"""

    @abstractmethod
    async def create_short_code(self, full_url: str) -> ShortLink:
        """Создание короткого кода ссылки"""
