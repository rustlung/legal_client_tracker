from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, field_validator, model_validator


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
    telegram_chat_id: str | None = None
    email_to: EmailStr | None = None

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
            raise ValueError("telegram_chat_id is required when Telegram notifications are enabled")
        if self.email_enabled and self.email_to is None:
            raise ValueError("email_to is required when email notifications are enabled")
        return self
