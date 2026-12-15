from fastapi import FastAPI

from api.v1.router import api_v1_router


def register_routers(app: FastAPI) -> bool:
    app.include_router(api_v1_router)

    return True
