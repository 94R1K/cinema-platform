"""Преобразование ошибок сервиса в ответы HTTP."""

from fastapi import Request
from fastapi.responses import JSONResponse


async def unavailable(request: Request, exc: Exception) -> JSONResponse:
    """Преобразовать ошибку брокера в ответ HTTP 503.

    FastAPI передаёт исходный запрос и исключение издателя. Клиент получает
    общее описание ошибки без адреса брокера и параметров подключения.
    """
    return JSONResponse(
        status_code=503, content={"detail": "Нет подтверждения RabbitMQ"}
    )
