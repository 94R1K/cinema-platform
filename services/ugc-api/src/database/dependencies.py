from typing import Annotated

from fastapi import Depends, Request
from pymongo import AsyncMongoClient


def get_mongo_client(request: Request) -> AsyncMongoClient:
    return request.app.state.mongo_client


MongoClientDependency = Annotated[
    AsyncMongoClient,
    Depends(get_mongo_client),
]
