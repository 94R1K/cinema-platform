import asyncio
import logging

from sqlalchemy import select

from db import async_session, engine
from models import TemplateTag


async def main() -> None:
    try:
        async with async_session() as session:
            await session.execute(select(TemplateTag.name).limit(1))
        logging.info("База данных уведомлений доступна")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
