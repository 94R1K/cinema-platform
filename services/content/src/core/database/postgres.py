from abc import ABC, abstractmethod
from typing import Any


class PostgresDatabaseABC(ABC):
    @abstractmethod
    async def get_films(self) -> list[Any]: ...

    @abstractmethod
    async def get_persons(self) -> list[Any]: ...

    @abstractmethod
    async def get_genres(self) -> list[Any]: ...
