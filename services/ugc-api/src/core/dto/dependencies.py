from typing import Annotated

from fastapi import Query

from .params import LimitOffsetParams

LimitOffsetParamsDependency = Annotated[
    LimitOffsetParams,
    Query(),
]
