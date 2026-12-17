"""Точка входа FastAPI приложения метрик."""

import logging
import os
from contextlib import asynccontextmanager

import sentry_sdk
from aiokafka import AIOKafkaProducer
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from httpx import AsyncClient, Timeout
from redis.asyncio import Redis
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration

from api.exception_handlers import register_exception_handlers
from api.middlewares import register_middlewares
from api.routers.metrics import router
from clients import AuthClient
from core.config import settings
from core.publications import PublicationConflict, PublicationUnavailable
from core.publisher import PublishError
from infrastructure.kafka import KafkaEventPublisher
from infrastructure.publications import RedisPublicationStore

logger = logging.getLogger(__name__)

sentry_dsn = os.getenv("SENTRY_DSN")
if sentry_dsn:
    sentry_sdk.init(
        dsn=sentry_dsn,
        integrations=[StarletteIntegration(), FastApiIntegration()],
        auto_session_tracking=False,
        send_default_pii=False,
        include_local_variables=False,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Открыть Kafka producer и общее хранилище публикаций."""

    producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        enable_idempotence=True,
        request_timeout_ms=10000,
    )

    redis = Redis.from_url(settings.redis_url, decode_responses=True)
    producer_started = False

    try:
        await redis.ping()
        await producer.start()
        producer_started = True

        app.state.publisher = KafkaEventPublisher(producer)
        app.state.publications = RedisPublicationStore(redis)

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
    finally:
        try:
            if producer_started:
                await producer.stop()
        finally:
            await redis.aclose()


app = FastAPI(
    title=settings.project_name,
    version="1.0.0",
    docs_url="/api/metrics/openapi",
    openapi_url="/api/metrics/openapi.json",
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Вернуть предусмотренный контрактом код при ошибке схемы запроса."""
    return JSONResponse(
        status_code=400,
        content={"detail": "Событие не соответствует схеме"},
    )


@app.exception_handler(PublishError)
async def handle_publish_error(request: Request, exc: PublishError) -> JSONResponse:
    """Ответить 503, если Kafka не подтвердила публикацию."""
    logger.error("Не удалось опубликовать метрику: %s", exc, exc_info=exc)
    return JSONResponse(
        status_code=503, content={"detail": "Доставка события в Kafka не подтверждена"}
    )


@app.exception_handler(PublicationConflict)
async def handle_publication_conflict(
    request: Request, exc: PublicationConflict
) -> JSONResponse:
    """Отклонить повторное использование event_id для другого события."""
    return JSONResponse(
        status_code=409,
        content={"detail": "event_id уже используется для другого события"},
    )


@app.exception_handler(PublicationUnavailable)
async def handle_publication_unavailable(
    request: Request, exc: PublicationUnavailable
) -> JSONResponse:
    """Не выдавать подтверждение без достоверного состояния публикации."""
    logger.error("Состояние публикации метрики недоступно: %s", exc, exc_info=exc)
    return JSONResponse(
        status_code=503, content={"detail": "Статус доставки события неизвестен"}
    )


register_middlewares(app)
register_exception_handlers(app)

app.include_router(router)
