"""Настройки журналирования соединения с RabbitMQ."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager


def keep_driver_log(record: logging.LogRecord) -> bool:
    """Пропустить сообщения драйвера, кроме повторных уведомлений о потере связи.

    Издатель сам сообщает о недоступности брокера. Остальные ошибки драйвера
    сохраняем, чтобы видеть нарушения протокола и ошибки обработки сообщений.
    """
    return not str(record.msg).startswith(
        ("error when creating transport:", "Unexpected connection close from remote")
    )


@contextmanager
def filter_driver_logs() -> Iterator[None]:
    """Убрать повторные сообщения драйвера на время работы издателя.

    Фильтр действует только на журнал соединения aiormq. При остановке
    приложения исходные настройки журнала восстанавливаются.
    """
    driver = logging.getLogger("aiormq.connection")
    driver.addFilter(keep_driver_log)
    try:
        yield
    finally:
        driver.removeFilter(keep_driver_log)
