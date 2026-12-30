from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from .postgres import get_session


PostgresSession = Annotated[AsyncSession, Depends(get_session)]
