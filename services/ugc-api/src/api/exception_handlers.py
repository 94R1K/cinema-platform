from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from core.exceptions import ApplicationError


def register_exception_handlers(app: FastAPI) -> None:

    @app.exception_handler(ApplicationError)
    async def application_exception_handler(
        _request: Request,
        exc: ApplicationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": str(exc)},
            headers=exc.headers,
        )
