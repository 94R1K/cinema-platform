from api.v1.routers import healthcheck_router, redirect_router, short_link_router
from fastapi import FastAPI


def register_routers(app: FastAPI) -> bool:
    app.include_router(healthcheck_router)
    app.include_router(short_link_router)
    app.include_router(redirect_router)

    return True
