from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError


class NotificationSettingsRead(BaseModel):
    id: int
    telegram_enabled: bool
    email_enabled: bool
    telegram_chat_id: str | None
    email_to: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class NotificationSettingsUpdate(BaseModel):
    telegram_enabled: bool
    email_enabled: bool
    telegram_chat_id: str | None = Field(default=None, max_length=255)
    email_to: EmailStr | None = Field(default=None, max_length=255)

    @field_validator("telegram_chat_id", "email_to", mode="before")
    @classmethod
    def empty_string_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            if value == "":
                return None
        return value

    @model_validator(mode="after")
    def validate_enabled_channels(self):
        if self.telegram_enabled and self.telegram_chat_id is None:
            raise PydanticCustomError(
                "telegram_chat_id_required",
                "Укажите Telegram Chat ID, если Telegram-уведомления включены",
            )
        if self.email_enabled and self.email_to is None:
            raise PydanticCustomError(
                "email_to_required",
                "Укажите email получателя, если email-уведомления включены",
            )
        return self
