
from pydantic import BaseModel, ConfigDict


class ClothingItemCreate(BaseModel):
    name: str
    category: str
    color: str | None = None
    pattern: str | None = None
    season: str | None = None
    image_url: str | None = None


class ClothingItemUpdate(BaseModel):
    name: str
    category: str
    color: str | None = None
    pattern: str | None = None
    season: str | None = None
    image_url: str | None = None


class ClothingItemResponse(BaseModel):
    id: int
    name: str
    category: str
    color: str | None
    pattern: str | None
    season: str | None
    image_url: str | None
    user_id: int

    model_config = ConfigDict(from_attributes=True)
