from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class CreateBookmarkRequest(BaseModel):
    movie_id: UUID


class BookmarkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    movie_id: UUID
    created: datetime
