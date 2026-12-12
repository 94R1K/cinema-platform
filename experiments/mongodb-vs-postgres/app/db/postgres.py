from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.models.postgres import Base
from app.settings import Settings


class PostgresDatabase:
    def __init__(self, settings: Settings) -> None:
        self.engine = create_async_engine(
            settings.postgres_dsn,
            pool_size=max(10, settings.benchmark_concurrency * 2),
            max_overflow=settings.benchmark_concurrency,
            pool_pre_ping=True,
            echo=False,
        )
        self.sessions = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    async def initialize(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def reset(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)

    async def close(self) -> None:
        await self.engine.dispose()
