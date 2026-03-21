from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PostCreate(BaseModel):
    title: str
    content: str


class PostReplace(BaseModel):
    # PUT — полная замена, оба поля обязательны
    title: str
    content: str


class PostUpdate(BaseModel):
    # PATCH — частичное обновление, все поля опциональны
    title: str | None = None
    content: str | None = None


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    views: int
    created_at: datetime
    updated_at: datetime
