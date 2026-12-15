from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=32,
                                            pattern=r"^[a-zA-Zа-яА-ЯёЁ0-9_]+$")]
MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class Credentials(BaseModel):
    username: Username
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Пароль не может состоять только из пробелов")
        return value


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: Username


class TokenOut(BaseModel):
    access_token: str = Field(min_length=1)
    token_type: Literal["bearer"] = "bearer"


class DatedRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        # SQLite использует UTC для CURRENT_TIMESTAMP и возвращает дату без зоны.
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class SessionOut(DatedRecord):
    id: UUID


class SessionItem(SessionOut):
    title: str = Field(min_length=1, max_length=2000)


class MessageIn(BaseModel):
    session_id: UUID
    text: MessageText


class MessageOut(DatedRecord):
    id: int
    sender: Literal["user", "bot"]
    text: MessageText


class Exchange(BaseModel):
    user: MessageOut
    bot: MessageOut
