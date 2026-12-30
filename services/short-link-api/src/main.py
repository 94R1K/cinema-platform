import os
from contextlib import asynccontextmanager

import sentry_sdk
from api.exception_handlers import register_exception_handlers
from api.middlewares import register_middlewares
from api.v1.router_register import register_routers
from clients import AuthClient
from core.config import settings
from fastapi import FastAPI
from httpx import AsyncClient, Timeout
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration


sentry_dsn = os.getenv("SENTRY_DSN")
if sentry_dsn:
    sentry_sdk.init(
        dsn=sentry_dsn,
        integrations=[StarletteIntegration(), FastApiIntegration()],
        auto_session_tracking=False,
        send_default_pii=False,
        include_local_variables=False,
    )


def create_app():
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with AsyncClient(
            timeout=Timeout(
                timeout=3.0,
                connect=2.0,
            ),
        ) as auth_http_client:
            app.state.auth_client = AuthClient(
                base_url=settings.auth_service_url,
                client=auth_http_client,
                api_key=settings.auth_service_internal_api_key.get_secret_value(),
            )
        yield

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


app = create_app()
