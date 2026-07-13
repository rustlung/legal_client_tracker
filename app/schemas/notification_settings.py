from datetime import datetime

from pydantic import BaseModel, ConfigDict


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
    telegram_enabled: bool | None = None
    email_enabled: bool | None = None
    telegram_chat_id: str | None = None
    email_to: str | None = None
