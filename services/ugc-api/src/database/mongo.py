from typing import Any

from beanie import init_beanie
from pymongo import AsyncMongoClient

from core.config import settings
from models.mongo import MONGO_DOCUMENTS


async def init_mongodb(
    mongo_client: AsyncMongoClient[dict[str, Any]],
) -> None:
    await mongo_client.admin.command("ping")

    await init_beanie(
        database=mongo_client[settings.ugc_database],
        document_models=MONGO_DOCUMENTS,
    )
