from beanie import init_beanie
from pymongo import AsyncMongoClient

from app.models.mongo import MONGO_DOCUMENTS
from app.settings import Settings


class MongoDatabase:
    def __init__(self, settings: Settings) -> None:
        self.client = AsyncMongoClient(
            settings.mongo_uri,
            maxPoolSize=max(20, settings.benchmark_concurrency * 2),
            minPoolSize=5,
            appname="ugc-storage-benchmark-beanie",
        )
        self.database = self.client[settings.mongo_database]

    async def initialize(self) -> None:
        await self.client.admin.command("ping")
        await init_beanie(
            database=self.database,
            document_models=MONGO_DOCUMENTS,
        )

    async def reset(self) -> None:
        await self.client.drop_database(self.database.name)

    async def close(self) -> None:
        await self.client.close()
