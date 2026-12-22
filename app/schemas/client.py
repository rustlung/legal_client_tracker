from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic_core import PydanticCustomError

from app.models import ClientStatus


class ClientCreate(BaseModel):
    name: str = Field(max_length=255)
    phone: str = Field(max_length=50)
    status: ClientStatus = ClientStatus.NEW

    @field_validator("name")
    @classmethod
    def validate_name_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise PydanticCustomError("empty_name", "Имя клиента обязательно для заполнения")
        return value.strip()

    @field_validator("phone")
    @classmethod
    def validate_phone_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise PydanticCustomError("empty_phone", "Телефон обязателен для заполнения")
        return value.strip()


class ClientRead(BaseModel):
    id: int
    name: str
    phone: str
    status: ClientStatus
    created_at: datetime
    updated_at: datetime
    notification_preview: dict[str, dict[str, object]] | None = None

    model_config = ConfigDict(from_attributes=True)


class ClientStatusUpdate(BaseModel):
    status: ClientStatus
