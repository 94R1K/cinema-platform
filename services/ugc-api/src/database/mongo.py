from beanie import init_beanie
from pymongo import AsyncMongoClient

from core.config import settings
from models.mongo import MONGO_DOCUMENTS


async def init_mongodb(client: AsyncMongoClient) -> None:
    await client.admin.command("ping")

    await init_beanie(
        database=client[settings.ugc_database],
        document_models=MONGO_DOCUMENTS,
    )
