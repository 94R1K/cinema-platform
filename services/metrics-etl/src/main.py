"""Точка входа процесса Kafka → ClickHouse."""

import asyncio
import logging
import os
import signal

import sentry_sdk
from aiohttp import ClientSession, ClientTimeout, TCPConnector
from aiokafka import AIOKafkaConsumer, AIOKafkaProducer

from core.config import settings
from core.events import TOPIC_MODELS
from infrastructure.clickhouse import ClickHouseEventSink
from infrastructure.kafka import KafkaDeadLetterPublisher, KafkaEventSource
from services.pipeline import MetricsETL
from services.transformer import MetricEventTransformer

logger = logging.getLogger(__name__)


async def run() -> None:
    """Собрать зависимости и обрабатывать события до завершения процесса."""
    current_task = asyncio.current_task()
    if current_task is not None:
        asyncio.get_running_loop().add_signal_handler(
            signal.SIGTERM, current_task.cancel
        )

    consumer = AIOKafkaConsumer(
        *TOPIC_MODELS,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.kafka_consumer_group,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
        fetch_max_bytes=4 * 1024 * 1024,
        max_partition_fetch_bytes=1024 * 1024,
    )
    source = KafkaEventSource(
        consumer=consumer,
        batch_size=settings.batch_size,
        poll_timeout_ms=settings.poll_timeout_ms,
    )
    producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        enable_idempotence=True,
        request_timeout_ms=10000,
    )
    await producer.start()
    try:
        async with ClientSession(
            timeout=ClientTimeout(total=30),
            connector=TCPConnector(limit=1),
        ) as session:
            sink = ClickHouseEventSink(
                session=session,
                url=settings.clickhouse_url,
                database=settings.clickhouse_database,
                user=settings.clickhouse_user,
                password=settings.clickhouse_password.get_secret_value(),
            )
            pipeline = MetricsETL(
                source=source,
                transformer=MetricEventTransformer(),
                sink=sink,
                dead_letters=KafkaDeadLetterPublisher(producer),
                retry_delay_seconds=settings.retry_delay_seconds,
            )
            await pipeline.run()
    finally:
        await producer.stop()


def main() -> None:
    """Запустить асинхронный процесс и завершиться без трассировки по SIGTERM."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    sentry_dsn = os.getenv("SENTRY_DSN")
    if sentry_dsn:
        sentry_sdk.init(
            dsn=sentry_dsn,
            default_integrations=False,
            auto_session_tracking=False,
            send_default_pii=False,
            include_local_variables=False,
        )

    try:
        asyncio.run(run())
    except KeyboardInterrupt, asyncio.CancelledError:
        logger.info("Перенос метрик остановлен")
    except Exception as exc:
        logger.exception("Перенос метрик завершился с ошибкой")
        if sentry_dsn:
            sentry_sdk.capture_exception(exc)
            sentry_sdk.flush(timeout=2)
        raise


if __name__ == "__main__":
    main()
