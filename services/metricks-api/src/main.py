"""Точка входа FastAPI приложения метрик."""

import logging
from contextlib import asynccontextmanager

from aiokafka import AIOKafkaProducer
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from api.routers.metrics import router
from core.config import settings
from core.publisher import PublishError
from infrastructure.kafka import KafkaEventPublisher

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Открыть один Kafka producer на весь срок работы приложения."""
    producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        enable_idempotence=True,
        request_timeout_ms=10000,
    )
    try:
        await producer.start()
        app.state.publisher = KafkaEventPublisher(producer)
        yield
    finally:
        await producer.stop()


app = FastAPI(
    title=settings.project_name,
    version="1.0.0",
    docs_url="/api/metrics/openapi",
    openapi_url="/api/metrics/openapi.json",
    lifespan=lifespan,
)


@app.exception_handler(PublishError)
async def handle_publish_error(request: Request, exc: PublishError) -> JSONResponse:
    """Ответить 503, если Kafka не подтвердила публикацию."""
    logger.error("Failed to publish metric: %s", exc, exc_info=exc)
    return JSONResponse(
        status_code=503, content={"detail": "Metric delivery not confirmed"}
    )


app.include_router(router)
