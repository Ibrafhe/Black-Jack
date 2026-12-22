from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserIn(BaseModel):
    model_config = ConfigDict(extra="forbid")       # a body with "role" gets 422

    name: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=8)
    display_name: str | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    display_name: str
    role: str


class RoleIn(BaseModel):
    role: Literal["user", "admin"]


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshIn(BaseModel):
    refresh_token: str


class LotIn(BaseModel):
    title: str = Field(min_length=1)
    start_price: int = Field(gt=0)


class LotPatch(BaseModel):
    title: str = Field(default=None, min_length=1)
    start_price: int = Field(default=None, gt=0)


class LotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    start_price: int
    owner: str

    @field_validator("owner", mode="before")
    @classmethod
    def owner_name(cls, user):
        return user.name


class BidIn(BaseModel):
    amount: int = Field(gt=0)


class BidOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: int
    author: str

    @field_validator("author", mode="before")
    @classmethod
    def author_name(cls, user):
        return user.name
