from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

from app.models import ClientStatus


class ClientCreate(BaseModel):
    name: str
    phone: str
    status: ClientStatus = ClientStatus.NEW

    @field_validator("name", "phone")
    @classmethod
    def validate_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Field must not be empty")
        return value.strip()


class ClientRead(BaseModel):
    id: int
    name: str
    phone: str
    status: ClientStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClientStatusUpdate(BaseModel):
    status: ClientStatus
