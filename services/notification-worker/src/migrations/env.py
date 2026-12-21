import asyncio
import logging

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.schema import CreateSchema

from config import settings
from db import engine
from models import SCHEMA, Base


logging.basicConfig(level=logging.INFO)


def include_name(name, type_, _parent_names):
    return type_ != "schema" or name == SCHEMA


def run_migrations(connection: Connection | None = None) -> None:
    context.configure(
        connection=connection,
        url=settings.postgres_url,
        target_metadata=Base.metadata,
        include_schemas=True,
        include_name=include_name,
        version_table_schema=SCHEMA,
        literal_binds=context.is_offline_mode(),
    )
    with context.begin_transaction():
        # Alembic создаёт таблицу версий раньше первой миграции.
        context.execute(CreateSchema(SCHEMA, if_not_exists=True))
        context.run_migrations()


async def run_online() -> None:
    try:
        async with engine.connect() as connection:
            await connection.run_sync(run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations()
else:
    asyncio.run(run_online())
