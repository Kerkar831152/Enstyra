
from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Literal
from pydantic import Field


Gender = Literal["male", "female", "prefer_not_to_say"]


class StylePreferences(BaseModel):
    styles: list[str] = Field(default_factory=list)
    colours: list[str] = Field(default_factory=list)
    occasion: str | None = None


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    gender: Gender | None = None


class UserUpdate(BaseModel):
    name: str | None = None
    gender: Gender | None = None
    style_preferences: StylePreferences | None = None


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    is_active: bool
    gender: Gender | None = None
    style_preferences: StylePreferences | None = None

    model_config = ConfigDict(from_attributes=True)
