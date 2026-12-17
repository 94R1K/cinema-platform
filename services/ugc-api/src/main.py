from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from logging import config as logging_config
from typing import Any

import sentry_sdk
from fastapi import FastAPI
from httpx import AsyncClient, Timeout
from pymongo import AsyncMongoClient
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration

from api.exception_handlers import register_exception_handlers
from api.middlewares import register_middlewares
from api.register_routers import register_routers
from clients import AuthClient, ContentClient
from core.config import settings
from core.logger import LOGGING
from database.mongo import init_mongodb

logging_config.dictConfig(LOGGING)

if settings.sentry_dsn:
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        integrations=[
            StarletteIntegration(),
            FastApiIntegration(),
        ],
        auto_session_tracking=False,
        send_default_pii=False,
        include_local_variables=False,
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    mongo_client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
        settings.mongo_dsn,
        maxPoolSize=50,
        minPoolSize=10,
        maxConnecting=5,
        waitQueueTimeoutMS=3_000,
        serverSelectionTimeoutMS=5_000,
        uuidRepresentation="standard",
    )

    try:
        await init_mongodb(mongo_client)

        async with AsyncClient(
            timeout=Timeout(
                timeout=3.0,
                connect=2.0,
            ),
        ) as http_client:
            app.state.mongo_client = mongo_client
            app.state.auth_client = AuthClient(
                base_url=settings.auth_service_url,
                client=http_client,
                api_key=settings.auth_service_internal_api_key.get_secret_value(),
            )
            app.state.content_client = ContentClient(
                base_url=settings.content_service_url,
                client=http_client,
            )

            yield
    finally:
        await mongo_client.close()


def create_fastapi_app() -> FastAPI:
    app = FastAPI(
        title=settings.project_name,
        version="1.0.0",
        docs_url="/api/openapi",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    register_middlewares(app)
    register_exception_handlers(app)
    register_routers(app)

    return app


fastapi_app = create_fastapi_app()
